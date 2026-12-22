"""Annotate text lines with Claude (the teacher) through Claude Code in non-interactive mode.

Each call sends a batch of 20-50 line images: Claude reads every image file with its Read
tool (at full resolution, one file per line) and returns structured JSON. Uses the
Claude Code subscription of the machine it runs on (``claude -p``), so it must run where
Claude Code is installed and logged in.

Resumable: predictions are appended to ``--out`` batch by batch and lines already there are
skipped, so a run stopped by the subscription's usage limits restarts where it stopped.
``--jobs N`` sends N batches at once. ``--prompt-version``, ``--effort`` and ``--scale`` select the
teacher variant (see results/teacher-calibration.md for the comparison).
``--backend openrouter`` sends the lines to another model through OpenRouter, ``--backend antigravity``
to a Gemini model through Google's Antigravity CLI with ``GEMINI_API_KEY``, ``--backend vibe`` to a
Mistral model through the Mistral Vibe CLI and OpenRouter (all paid: see ``--max-cost``).
A ``<out>.meta.json`` file records the model, the prompt, the CLI version and the dates:
every annotation of the project must come from the same teacher. The frozen teacher (2026-12-22) is
``claude-opus-5-6`` through Claude Code, default effort, prompt v1, 25 lines per call: the defaults here.

    python scripts/teacher_annotate.py --split-dir data/rimes/test \
        --out results/rimes_test/teacher-claude.jsonl
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from htr_distill.openrouter import FatalAPIError, build_payload, chat, load_key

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

# Separate experiment (results/teacher-doubt.md): v1 plus a list of the words the teacher is unsure of.
SYSTEM_PROMPT_DOUBT = SYSTEM_PROMPT_V1 + """
- For every line, also fill `doubtful` with the words of your transcription that you are not sure you read correctly, copied exactly as you wrote them, numbers included. Leave it empty when you are sure of the whole line. Always keep your best reading in the text."""

PROMPTS = {"v1": SYSTEM_PROMPT_V1, "v2": SYSTEM_PROMPT_V2, "v1-doubt": SYSTEM_PROMPT_DOUBT}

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
SCHEMA_DOUBT = copy.deepcopy(SCHEMA)
_ITEM = SCHEMA_DOUBT["properties"]["lines"]["items"]
_ITEM["properties"]["doubtful"] = {"type": "array", "items": {"type": "string"}}
_ITEM["required"].append("doubtful")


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
    """Return ({id: text}, run info); the doubtful words, if asked for, are in info["doubtful"]."""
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
        json.dumps(SCHEMA_DOUBT if system_prompt == SYSTEM_PROMPT_DOUBT else SCHEMA),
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
            if "doubtful" in item:
                info.setdefault("doubtful", {})[item["id"]] = item["doubtful"]
    return texts, info


USER_PROMPT_API = """Transcribe each of the following {n} line images, then answer with the JSON object only."""


USER_PROMPT_AGY = USER_PROMPT.replace("Read tool", "file viewing tool")
USER_PROMPT_VIBE = (
    "Transcribe each of the following {n} line images. Read every file with the file reading tool, one by one, "
    'then answer with only a JSON object {{"lines": [{{"id": "...", "text": "..."}}]}}.\n\n{listing}'
)


def call_openrouter(
    ids: list[str], img_dir: Path, model: str, timeout: int, system_prompt: str, effort: str | None, key: str,
    detail: str | None = None,
) -> tuple[dict[str, str], dict]:
    schema = SCHEMA_DOUBT if system_prompt == SYSTEM_PROMPT_DOUBT else SCHEMA
    payload = build_payload(ids, img_dir, model, system_prompt, USER_PROMPT_API.format(n=len(ids)), schema, effort, detail)
    try:
        answer, info = chat(payload, key, timeout)
    except FatalAPIError as e:
        raise QuotaError(str(e)) from None
    texts = {}
    for item in answer.get("lines", []):
        if item.get("id") in ids:
            texts[item["id"]] = " ".join(str(item.get("text", "")).split())
            if "doubtful" in item:
                info.setdefault("doubtful", {})[item["id"]] = item["doubtful"]
    return texts, info


# $ per million tokens (input, cached input, output): Antigravity reports tokens, not dollars. List
# prices read on 2026-12-21 at https://aistudio.google.com/docs/pricing (standard paid tier).
GEMINI_PRICES = {"gemini-4-carbon": (4.0, 0.2, 20.0), "gemini-4-neon": (3.0, 0.15, 15.0)}


def call_antigravity(
    ids: list[str], img_dir: Path, model: str, timeout: int, system_prompt: str, key: str, exe: str
) -> tuple[dict[str, str], dict]:
    """Like ``call_claude``: the agent opens every image itself. ``model`` includes the effort (``-low``)."""
    listing = "\n".join(f"- id `{i}`: {img_dir / (i + '.png')}" for i in ids)
    schema = SCHEMA_DOUBT if system_prompt == SYSTEM_PROMPT_DOUBT else SCHEMA
    settings = {
        "modelProvider": "gemini",
        "permissions": {
            "allow": [f"read_file({img_dir.as_posix()})"],
            "deny": ["command(*)", "write_file(*)", "mcp(*)"],
        },
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        (work / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        (work / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
        # There is no system prompt flag: GEMINI.md is appended to Antigravity's own instructions.
        (work / "GEMINI.md").write_text(system_prompt, encoding="utf-8")
        cmd = [exe, "--no-server", "--settings", str(work / "settings.json"), "--add-dir", str(img_dir)]
        cmd += ["--model", model, "--output-format", "json", "--json-schema", str(work / "schema.json")]
        cmd += ["--print-timeout", f"{timeout}s", "-p", USER_PROMPT_AGY.format(n=len(ids), listing=listing)]
        env = {**os.environ, "GEMINI_API_KEY": key}
        res = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=work, env=env,
            stdin=subprocess.DEVNULL, timeout=timeout + 30,
        )
    if not res.stdout.strip():
        raise RuntimeError(res.stderr.strip()[-500:] or f"agy exited with {res.returncode}")
    out = json.loads(res.stdout)
    if out.get("status") != "SUCCESS":
        msg = str(out.get("error"))[:500]
        raise (QuotaError if _is_fatal(msg) else RuntimeError)(msg)
    answer = out.get("structured_output") or json.loads(out["response"])
    use = out.get("usage") or {}
    new, cached, written = GEMINI_PRICES[model.rsplit("-", 1)[0]]
    tokens_out = use.get("output_tokens", 0) + use.get("thinking_tokens", 0)
    info = {
        "cost_usd": (new * use.get("input_tokens", 0) + cached * use.get("cache_read_tokens", 0) + written * tokens_out) / 1e6,
        "duration_ms": 1000 * out.get("duration_seconds", 0),
        "models": [model],
        "usage": {"output_tokens": tokens_out},
    }
    texts = {}
    for item in answer.get("lines", []):
        if item.get("id") in ids:
            texts[item["id"]] = " ".join(str(item.get("text", "")).split())
            if "doubtful" in item:
                info.setdefault("doubtful", {})[item["id"]] = item["doubtful"]
    return texts, info


# $ per million tokens (input, cached input, output) on OpenRouter, read on 2026-12-21.
VIBE_PRICES = {"mistralai/mistral-large-4-0": (0.7, 0.07, 2.1), "mistralai/mistral-5-flash": (0.084, 0.01, 0.24)}
VIBE_CONFIG = """active_model = "teacher"
enable_telemetry = false
enable_update_checks = false
[[providers]]
name = "openrouter"
api_base = "https://openrouter.ai/api/v1"
api_key_env_var = "OPENROUTER_API_KEY"
backend = "generic"
tool_result_images = true
[[models]]
name = "{model}"
provider = "openrouter"
alias = "teacher"
supports_images = true
max_images = 100
max_context_length = 1000000
input_price = {prices[0]}
cached_input_price = {prices[1]}
output_price = {prices[2]}
"""


def call_vibe(
    ids: list[str], img_dir: Path, model: str, timeout: int, system_prompt: str, effort: str | None, key: str, exe: str
) -> tuple[dict[str, str], dict]:
    """Like ``call_claude``: the agent opens every image itself. Vibe has no JSON schema option."""
    listing = "\n".join(f"- id `{i}`: {img_dir / (i + '.png')}" for i in ids)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        for d in ("home", "work"):
            (root / d).mkdir()
        config = VIBE_CONFIG.format(model=model, prices=VIBE_PRICES[model])
        (root / "home" / "config.toml").write_text(config, encoding="utf-8")
        (root / "system.md").write_text(system_prompt, encoding="utf-8")
        (root / "prompt.txt").write_text(USER_PROMPT_VIBE.format(n=len(ids), listing=listing), encoding="utf-8")
        cmd = [exe, "--workdir", str(root / "work"), "--trust", "--add-dir", str(img_dir)]
        cmd += ["--prompt-file", str(root / "prompt.txt"), "--system-prompt-file", str(root / "system.md")]
        cmd += ["--output", "json", "--output-dir", str(root / "out"), "--enabled-tools", "read_file"]
        # Vibe's own default is no thinking, unlike the direct API route: always state the level.
        cmd += ["--thinking", effort or "high", "--max-price", "0.5", "--time-limit", str(timeout)]
        env = {**os.environ, "OPENROUTER_API_KEY": key, "VIBE_HOME": str(root / "home")}
        res = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
            stdin=subprocess.DEVNULL, timeout=timeout + 60,
        )
        export_file = root / "out" / "export.json"
        if not export_file.exists():
            raise RuntimeError(res.stderr.strip()[-500:] or f"vibe exited with {res.returncode}")
        export = json.loads(export_file.read_text(encoding="utf-8"))
    if export.get("exit_code") or export.get("error"):
        msg = f"{export.get('stop_reason')} {export.get('error')} (${export.get('cost_usd')})"[:500]
        raise (QuotaError if _is_fatal(msg) else RuntimeError)(msg)
    events = json.loads(res.stdout)
    images = sum(e.get("type") == "effect" and "Image file" in json.dumps(e.get("state")) for e in events)
    messages = [e for e in events if e.get("type") == "message" and e.get("role") == "assistant"]
    text = "".join(c.get("text", "") for c in messages[-1]["content"])
    answer = json.loads(text[text.find("{") : text.rfind("}") + 1])
    info = {
        "cost_usd": export.get("cost_usd"),
        "duration_ms": 0,
        "models": [model],
        "images_opened": images,
        "usage": {"output_tokens": (export.get("usage") or {}).get("output_tokens", 0)},
    }
    texts = {i["id"]: " ".join(str(i.get("text", "")).split()) for i in answer.get("lines", []) if i.get("id") in ids}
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
    user_prompt = {"claude": USER_PROMPT, "openrouter": USER_PROMPT_API, "antigravity": USER_PROMPT_AGY, "vibe": USER_PROMPT_VIBE}[args.backend]
    prompt_hash = hashlib.sha256((system_prompt + user_prompt).encode()).hexdigest()[:12]
    if meta and (meta.get("model") != args.model or meta.get("prompt_sha") != prompt_hash):
        sys.exit(
            f"{path} was produced with model {meta.get('model')} / prompt {meta.get('prompt_sha')}; "
            f"refusing to mix with {args.model} / {prompt_hash}. Use another --out."
        )
    # Files written before these options existed have neither key: CLI default effort, scale 1.
    if meta and (meta.get("effort"), meta.get("scale", 1), meta.get("detail")) != (args.effort, args.scale, args.detail):
        sys.exit(f"{path} was produced with another --effort or --scale. Use another --out.")
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    meta.setdefault("started", now)
    meta.update(
        {
            "model": args.model,
            "prompt_version": args.prompt_version,
            "effort": args.effort,
            "scale": args.scale,
            **({"detail": args.detail} if args.detail else {}),
            "prompt_sha": prompt_hash,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "backend": args.backend,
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
    p.add_argument("--model", default="claude-opus-5-6", help="exact model id: the frozen teacher is the default")
    p.add_argument("--batch-size", type=int, default=25)
    p.add_argument("--limit", type=int)
    p.add_argument("--prompt-version", default="v1", choices=sorted(PROMPTS))
    p.add_argument("--effort", choices=("none", "minimal", "low", "medium", "high", "xhigh", "max"), help="default: the CLI's own default")
    p.add_argument("--detail", choices=("low", "high", "original"), help="openrouter backend: image detail sent to the provider (default: unset)")
    p.add_argument("--scale", type=int, default=1, help="enlarge the images N times before sending them")
    p.add_argument("--backend", default="claude", choices=("claude", "openrouter", "antigravity", "vibe"))
    p.add_argument("--vibe", default="vibe", help="path of the Mistral Vibe CLI")
    p.add_argument("--agy", default="agy", help="path of the Antigravity CLI")
    p.add_argument("--max-cost", type=float, default=2.0, help="paid backends: start no new batch past this many dollars")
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

    key = None
    if args.backend == "openrouter":
        try:
            key = load_key()
        except FatalAPIError as e:
            sys.exit(str(e))
        cli_version = "OpenRouter API"
    elif args.backend == "vibe":
        try:
            key = load_key()
        except FatalAPIError as e:
            sys.exit(str(e))
        if args.model not in VIBE_PRICES:
            sys.exit(f"no price known for {args.model}: add it to VIBE_PRICES")
        if args.prompt_version == "v1-doubt":
            sys.exit("--backend vibe does not support v1-doubt")
        cli_version = subprocess.run([args.vibe, "--version"], capture_output=True, text=True).stdout.strip()
    elif args.backend == "antigravity":
        try:
            key = load_key(name="GEMINI_API_KEY")
        except FatalAPIError as e:
            sys.exit(str(e))
        if args.model.rsplit("-", 1)[0] not in GEMINI_PRICES:
            sys.exit(f"no price known for {args.model}: add it to GEMINI_PRICES")
        version = subprocess.run([args.agy, "--version"], capture_output=True, text=True).stdout.strip()
        cli_version = f"Antigravity {version}"
    else:
        cli_version = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    meta_path = args.out.with_suffix(".meta.json")
    write_meta(meta_path, args, cli_version)

    batches = [todo[b : b + args.batch_size] for b in range(0, len(todo), args.batch_size)]
    stop = threading.Event()
    spent = {"usd": 0.0}

    def annotate(k: int, img_dir: Path) -> tuple[dict[str, str], dict] | None:
        for attempt in range(args.retries + 1):
            if stop.is_set():
                return None
            try:
                system_prompt = PROMPTS[args.prompt_version]
                if key:
                    if spent["usd"] >= args.max_cost:
                        raise QuotaError(f"--max-cost ${args.max_cost} reached")
                    if args.backend == "antigravity":
                        result = call_antigravity(
                            batches[k], img_dir, args.model, args.timeout, system_prompt, key, args.agy
                        )
                    elif args.backend == "vibe":
                        result = call_vibe(
                            batches[k], img_dir, args.model, args.timeout, system_prompt, args.effort, key, args.vibe
                        )
                    else:
                        result = call_openrouter(
                            batches[k], img_dir, args.model, args.timeout, system_prompt, args.effort, key, args.detail
                        )
                    spent["usd"] += result[1].get("cost_usd") or 0.0
                    return result
                return call_claude(batches[k], img_dir, args.model, args.timeout, system_prompt, args.effort)
            except QuotaError:
                stop.set()  # the batches not started yet are left for a later run
                raise
            except (RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
                print(f"batch {k}: attempt {attempt + 1} failed: {e}", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        print(f"batch {k}: giving up, lines left for a later run", file=sys.stderr)
        return None

    n_done, n_sent, cost, call_s, out_tokens, in_tokens, quota = 0, 0, 0.0, 0.0, 0, 0, None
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
                    if i in info.get("doubtful", {}):
                        rec["doubtful"] = info["doubtful"][i]
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            n_done += len(texts)
            n_sent += len(batch)
            cost += info.get("cost_usd") or 0.0
            call_s += (info.get("duration_ms") or 0) / 1000
            out_tokens += (info.get("usage") or {}).get("output_tokens", 0)
            in_tokens += (info.get("usage") or {}).get("input_tokens", 0)
            if info["models"] and not any(args.model in m for m in info["models"]):
                print(f"warning: requested {args.model}, CLI reports {info['models']}", file=sys.stderr)
            print(
                f"{n_sent}/{len(todo)} lines ({len(texts)}/{len(batch)} returned), "
                f"{call_s / max(n_done, 1):.1f} s/line of call time, {out_tokens / max(n_done, 1):.0f} output tokens/line, "
                f"API-equivalent cost ${cost:.2f}" + (f", {in_tokens / max(n_sent, 1):.0f} input tokens/line" if in_tokens else ""),
                flush=True,
            )
    if quota:
        print(f"Stopped (usage limit or login). Rerun the same command later to resume.\n{quota}")


if __name__ == "__main__":
    main()
