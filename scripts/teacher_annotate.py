"""Annotate text lines with Claude (the teacher) through Claude Code in non-interactive mode.

Each call sends a batch of 20-50 line images: Claude reads every image file with its Read
tool (at full resolution, one file per line) and returns structured JSON. Uses the
Claude Code subscription of the machine it runs on (``claude -p``), so it must run where
Claude Code is installed and logged in.

Resumable: predictions are appended to ``--out`` batch by batch and lines already there are
skipped, so a run stopped by the subscription's usage limits restarts where it stopped.
A ``<out>.meta.json`` file records the model, the prompt, the CLI version and the dates:
every annotation of the project must come from the same teacher.

    python scripts/teacher_annotate.py --split-dir data/rimes/test \
        --out results/rimes_test/teacher-claude.jsonl --model claude-opus-5-5
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROMPT_VERSION = "v1"

SYSTEM_PROMPT = """You are an expert palaeographer producing diplomatic transcriptions of \
handwritten French documents for a ground-truth dataset.

Rules:
- Transcribe exactly what is written, character by character.
- Keep the original spelling, including mistakes and archaic forms. Do not modernise.
- Keep abbreviations as written (e.g. "d°", "Mr", "St", superscripts written inline). Do not expand them.
- Keep the original capitalisation, punctuation, accents (or their absence) and numbers.
- Do not complete words cut by the image edge; transcribe the visible part.
- Ignore ruling lines and table borders. If a word is truly illegible, give your best reading; never leave a line empty when ink is visible.
- One image = one line of text: output it on a single line."""

USER_PROMPT = """Transcribe each of the following {n} line images. Read every file with the \
Read tool, one by one, then answer with the JSON object only.

{listing}"""

SCHEMA = {
    "type": "object",
    "properties": {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "string"}, "text": {"type": "string"}},
                "required": ["id", "text"],
            },
        }
    },
    "required": ["lines"],
}


class QuotaError(RuntimeError):
    """Usage limits or authentication: retrying now cannot help, so the run stops."""


_FATAL = ("usage limit", "rate limit", "limit reached", "quota", "authentication", "not signed in", "login")


def _is_fatal(msg: str) -> bool:
    return any(k in msg.lower() for k in _FATAL)


def parse_output(stdout: str) -> tuple[dict, dict]:
    """Return (structured answer, run info) from ``claude -p --output-format json``."""
    res = json.loads(stdout)
    if res.get("is_error"):
        msg = str(res.get("result", ""))
        raise (QuotaError if _is_fatal(msg) else RuntimeError)(msg)
    answer = res.get("structured_output")
    if answer is None:  # fall back to a JSON object in the text result
        text = res.get("result", "")
        start, end = text.find("{"), text.rfind("}")
        answer = json.loads(text[start : end + 1])
    info = {
        "cost_usd": res.get("total_cost_usd"),
        "duration_ms": res.get("duration_ms"),
        "num_turns": res.get("num_turns"),
        "models": sorted((res.get("modelUsage") or {}).keys()),
        "usage": res.get("usage"),
    }
    return answer, info


def call_claude(ids: list[str], img_dir: Path, model: str, timeout: int) -> tuple[dict[str, str], dict]:
    listing = "\n".join(f"- id `{i}`: {img_dir / (i + '.png')}" for i in ids)
    cmd = [
        "claude",
        "-p",
        USER_PROMPT.format(n=len(ids), listing=listing),
        "--model",
        model,
        "--system-prompt",
        SYSTEM_PROMPT,
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(SCHEMA),
        "--tools",
        "Read",
        "--allowedTools",
        "Read",
        "--add-dir",
        str(img_dir),
        "--setting-sources",
        "",
        "--no-session-persistence",
    ]
    # Run from an empty folder so that no CLAUDE.md or project settings leak into the prompt.
    with tempfile.TemporaryDirectory() as tmp:
        res = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp, timeout=timeout)
    if res.returncode != 0 and not res.stdout.strip():
        err = res.stderr.strip() or f"claude exited with {res.returncode}"
        raise (QuotaError if _is_fatal(err) else RuntimeError)(err)
    answer, info = parse_output(res.stdout)
    texts = {}
    for item in answer.get("lines", []):
        if item.get("id") in ids:
            texts[item["id"]] = " ".join(str(item.get("text", "")).split())
    return texts, info


def write_meta(path: Path, args, cli_version: str) -> None:
    meta = {}
    if path.exists():
        meta = json.loads(path.read_text(encoding="utf-8"))
    prompt_hash = hashlib.sha256((SYSTEM_PROMPT + USER_PROMPT).encode()).hexdigest()[:12]
    if meta and (meta.get("model") != args.model or meta.get("prompt_sha") != prompt_hash):
        sys.exit(
            f"{path} was produced with model {meta.get('model')} / prompt {meta.get('prompt_sha')}; "
            f"refusing to mix with {args.model} / {prompt_hash}. Use another --out."
        )
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    meta.setdefault("started", now)
    meta.update(
        {
            "model": args.model,
            "prompt_version": PROMPT_VERSION,
            "prompt_sha": prompt_hash,
            "system_prompt": SYSTEM_PROMPT,
            "user_prompt": USER_PROMPT,
            "batch_size": args.batch_size,
            "last_run": now,
        }
    )
    meta.setdefault("cli_versions", [])
    if cli_version not in meta["cli_versions"]:
        meta["cli_versions"].append(cli_version)
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split-dir", type=Path, required=True, help="folder with images/ and gt.jsonl (text may be empty)")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--model", default="claude-opus-5-5", help="exact model id: keep it fixed for the whole project")
    p.add_argument("--batch-size", type=int, default=25)
    p.add_argument("--limit", type=int)
    p.add_argument("--retries", type=int, default=2, help="retries per batch on non-quota errors")
    p.add_argument("--timeout", type=int, default=900, help="seconds per call")
    args = p.parse_args()

    img_dir = (args.split_dir / "images").resolve()
    ids = [json.loads(l)["id"] for l in open(args.split_dir / "gt.jsonl", encoding="utf-8") if l.strip()]
    if args.limit:
        ids = ids[: args.limit]
    done = set()
    if args.out.exists():
        done = {json.loads(l)["id"] for l in open(args.out, encoding="utf-8") if l.strip()}
    todo = [i for i in ids if i not in done]
    print(f"{len(done)} lines already annotated, {len(todo)} to go")
    if not todo:
        return

    cli_version = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    meta_path = args.out.with_suffix(".meta.json")
    write_meta(meta_path, args, cli_version)

    t0, n_done, cost = time.time(), 0, 0.0
    with open(args.out, "a", encoding="utf-8") as fh:
        for b in range(0, len(todo), args.batch_size):
            batch = todo[b : b + args.batch_size]
            for attempt in range(args.retries + 1):
                try:
                    texts, info = call_claude(batch, img_dir, args.model, args.timeout)
                    break
                except QuotaError as e:
                    print(f"Stopping (usage limit or login). Rerun the same command later to resume.\n{e}")
                    return
                except (RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
                    print(f"batch {b // args.batch_size}: attempt {attempt + 1} failed: {e}", file=sys.stderr)
                    time.sleep(10 * (attempt + 1))
            else:
                print(f"batch {b // args.batch_size}: giving up, lines left for a later run", file=sys.stderr)
                continue
            stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            for i in batch:  # lines the model skipped stay missing and are retried next run
                if i in texts:
                    rec = {"id": i, "text": texts[i], "model": args.model, "prompt_version": PROMPT_VERSION, "date": stamp}
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            n_done += len(texts)
            cost += info.get("cost_usd") or 0.0
            if info["models"] and not any(args.model in m for m in info["models"]):
                print(f"warning: requested {args.model}, CLI reports {info['models']}", file=sys.stderr)
            print(
                f"{b + len(batch)}/{len(todo)} lines ({len(texts)}/{len(batch)} returned), "
                f"{(time.time() - t0) / max(n_done, 1):.1f} s/line, API-equivalent cost ${cost:.2f}",
                flush=True,
            )


if __name__ == "__main__":
    main()
