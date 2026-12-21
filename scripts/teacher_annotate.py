"""Annotate text lines with Claude (the teacher) through Claude Code in non-interactive mode.

Each call sends a batch of 20-50 line images: Claude reads every image file with its Read
tool (at full resolution, one file per line) and returns structured JSON. Uses the
Claude Code subscription of the machine it runs on (``claude -p``), so it must run where
Claude Code is installed and logged in.

Resumable: predictions are appended to ``--out`` batch by batch and lines already there are
skipped, so a run stopped by the subscription's usage limits restarts where it stopped.
``--jobs N`` sends N batches at once. ``--prompt-version``, ``--effort`` and ``--scale`` select the
teacher variant (see results/teacher-calibration.md for the comparison).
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
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SYSTEM_PROMPT_V1 = """You are an expert palaeographer producing diplomatic transcriptions of \
handwritten French documents for a ground-truth dataset.

Rules:
- Transcribe exactly what is written, character by character.
- Keep the original spelling, including mistakes and archaic forms. Do not modernise.
- Keep abbreviations as written (e.g. "d°", "Mr", "St", superscripts written inline). Do not expand them.
- Keep the original capitalisation, punctuation, accents (or their absence) and numbers.
- Do not complete words cut by the image edge; transcribe the visible part.
- Ignore ruling lines and table borders. If a word is truly illegible, give your best reading; never leave a line empty when ink is visible.
- One image = one line of text: output it on a single line."""

SYSTEM_PROMPT_V2 = SYSTEM_PROMPT_V1 + """
- Numbers: copy the digits one by one, exactly as drawn. Check each digit on its own shape; never replace a number with a more plausible one. Transcribe numbers that are struck through or overwritten too.
- Names of people and places: transcribe the letters you see. Never replace a name that is hard to read with a plausible one.
- Write a dot after an abbreviation only if the dot is on the page. Keep ditto marks as written ("d°", "do", "id", quotes).
- Do not transcribe strokes that only fill or tick an empty table cell, nor pieces of the neighbouring lines cut by the top or bottom edge."""

PROMPTS = {"v1": SYSTEM_PROMPT_V1, "v2": SYSTEM_PROMPT_V2}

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


def call_claude(
    ids: list[str], img_dir: Path, model: str, timeout: int, system_prompt: str = SYSTEM_PROMPT_V1, effort: str | None = None
) -> tuple[dict[str, str], dict]:
    listing = "\n".join(f"- id `{i}`: {img_dir / (i + '.png')}" for i in ids)
    cmd = [
        "claude",
        "-p",
        USER_PROMPT.format(n=len(ids), listing=listing),
        "--model",
        model,
        "--system-prompt",
        system_prompt,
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
    if effort:
        cmd += ["--effort", effort]
    # Run from an empty folder so that no CLAUDE.md or project settings leak into the prompt.
    with tempfile.TemporaryDirectory() as tmp:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=tmp, timeout=timeout)
    if res.returncode != 0 and not res.stdout.strip():
        err = res.stderr.strip() or f"claude exited with {res.returncode}"
        raise (QuotaError if _is_fatal(err) else RuntimeError)(err)
    answer, info = parse_output(res.stdout)
    texts = {}
    for item in answer.get("lines", []):
        if item.get("id") in ids:
            texts[item["id"]] = " ".join(str(item.get("text", "")).split())
    return texts, info


def enlarge(ids: list[str], src: Path, dest: Path, scale: int) -> None:
    from PIL import Image

    for i in ids:
        im = Image.open(src / f"{i}.png")
        im.resize((im.width * scale, im.height * scale), Image.Resampling.LANCZOS).save(dest / f"{i}.png")


def write_meta(path: Path, args, cli_version: str) -> None:
    meta = {}
    if path.exists():
        meta = json.loads(path.read_text(encoding="utf-8"))
    system_prompt = PROMPTS[args.prompt_version]
    prompt_hash = hashlib.sha256((system_prompt + USER_PROMPT).encode()).hexdigest()[:12]
    if meta and (meta.get("model") != args.model or meta.get("prompt_sha") != prompt_hash):
        sys.exit(
            f"{path} was produced with model {meta.get('model')} / prompt {meta.get('prompt_sha')}; "
            f"refusing to mix with {args.model} / {prompt_hash}. Use another --out."
        )
    # Files written before these options existed have neither key: CLI default effort, scale 1.
    if meta and (meta.get("effort"), meta.get("scale", 1)) != (args.effort, args.scale):
        sys.exit(f"{path} was produced with another --effort or --scale. Use another --out.")
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    meta.setdefault("started", now)
    meta.update(
        {
            "model": args.model,
            "prompt_version": args.prompt_version,
            "effort": args.effort,
            "scale": args.scale,
            "prompt_sha": prompt_hash,
            "system_prompt": system_prompt,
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
    p.add_argument("--prompt-version", default="v1", choices=sorted(PROMPTS))
    p.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"), help="default: the CLI's own default")
    p.add_argument("--scale", type=int, default=1, help="enlarge the images N times before sending them")
    p.add_argument("--jobs", type=int, default=1, help="batches sent at the same time")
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

    batches = [todo[b : b + args.batch_size] for b in range(0, len(todo), args.batch_size)]
    stop = threading.Event()

    def annotate(k: int, img_dir: Path) -> tuple[dict[str, str], dict] | None:
        for attempt in range(args.retries + 1):
            if stop.is_set():
                return None
            try:
                return call_claude(
                    batches[k], img_dir, args.model, args.timeout, PROMPTS[args.prompt_version], args.effort
                )
            except QuotaError:
                stop.set()  # the batches not started yet are left for a later run
                raise
            except (RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
                print(f"batch {k}: attempt {attempt + 1} failed: {e}", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        print(f"batch {k}: giving up, lines left for a later run", file=sys.stderr)
        return None

    n_done, n_sent, cost, call_s, out_tokens, quota = 0, 0, 0.0, 0.0, 0, None
    with (
        tempfile.TemporaryDirectory() as scaled,
        open(args.out, "a", encoding="utf-8", newline="\n") as fh,
        ThreadPoolExecutor(args.jobs) as pool,
    ):
        if args.scale > 1:
            enlarge(todo, img_dir, Path(scaled), args.scale)
            img_dir = Path(scaled).resolve()
        futures = [pool.submit(annotate, k, img_dir) for k in range(len(batches))]
        for batch, future in zip(batches, futures):  # written in order, whatever finishes first
            try:
                result = future.result()
            except QuotaError as e:
                quota = e
                continue
            if result is None:
                continue
            texts, info = result
            stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            for i in batch:  # lines the model skipped stay missing and are retried next run
                if i in texts:
                    rec = {"id": i, "text": texts[i], "model": args.model, "prompt_version": args.prompt_version, "date": stamp}
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            n_done += len(texts)
            n_sent += len(batch)
            cost += info.get("cost_usd") or 0.0
            call_s += (info.get("duration_ms") or 0) / 1000
            out_tokens += (info.get("usage") or {}).get("output_tokens", 0)
            if info["models"] and not any(args.model in m for m in info["models"]):
                print(f"warning: requested {args.model}, CLI reports {info['models']}", file=sys.stderr)
            print(
                f"{n_sent}/{len(todo)} lines ({len(texts)}/{len(batch)} returned), "
                f"{call_s / max(n_done, 1):.1f} s/line of call time, {out_tokens / max(n_done, 1):.0f} output tokens/line, "
                f"API-equivalent cost ${cost:.2f}",
                flush=True,
            )
    if quota:
        print(f"Stopped (usage limit or login). Rerun the same command later to resume.\n{quota}")


if __name__ == "__main__":
    main()
