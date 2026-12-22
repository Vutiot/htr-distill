"""Minimal OpenRouter client to try other teachers on the same lines (standard library only).

The key is read from the ``OPENROUTER_API_KEY`` environment variable, or from a ``.env`` file
(git-ignored) holding ``OPENROUTER_API_KEY=...``. It is never printed nor written anywhere.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://openrouter.ai/api/v1/chat/completions"


class FatalAPIError(RuntimeError):
    """Bad key, no credit or refused request: retrying cannot help."""


def load_key(env_file: Path = Path(".env"), name: str = "OPENROUTER_API_KEY") -> str:
    key = os.environ.get(name, "")
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            var, sep, value = line.strip().removeprefix("export ").partition("=")
            if sep and var.strip() == name:
                key = value.strip().strip("\"'")
    if not key:
        raise FatalAPIError(f"no {name} in the environment or in {env_file}")
    return key


def build_payload(
    ids: list[str], img_dir: Path, model: str, system_prompt: str, user_prompt: str, schema: dict, effort: str | None,
    detail: str | None = None,
) -> dict:
    """One request for a batch of lines: each image is preceded by its id."""
    content: list[dict] = [{"type": "text", "text": user_prompt}]
    for i in ids:
        data = base64.b64encode((img_dir / f"{i}.png").read_bytes()).decode()
        content.append({"type": "text", "text": f"id `{i}`:"})
        image = {"url": f"data:image/png;base64,{data}"}
        if detail:  # OpenAI image detail ("low", "high", "original"); unset = the provider's default
            image["detail"] = detail
        content.append({"type": "image_url", "image_url": image})
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": content}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "transcription", "strict": False, "schema": schema},
        },
        "usage": {"include": True},
    }
    if effort:
        payload["reasoning"] = {"effort": effort}
    return payload


def parse_response(res: dict) -> tuple[dict, dict]:
    """Return (JSON answer, run info with the same keys as the Claude Code backend)."""
    if "error" in res:
        raise RuntimeError(str(res["error"].get("message", res["error"])))
    choice = res["choices"][0]
    if choice.get("finish_reason") == "length":
        raise RuntimeError("answer cut by the output limit")
    text = choice["message"].get("content") or ""
    answer = json.loads(text[text.find("{") : text.rfind("}") + 1])
    usage = res.get("usage") or {}
    info = {
        "cost_usd": usage.get("cost"),
        "models": [res["model"]] if res.get("model") else [],
        "provider": res.get("provider"),
        "usage": {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        },
    }
    return answer, info


def chat(payload: dict, key: str, timeout: int) -> tuple[dict, dict]:
    req = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            res = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        msg = f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}"
        # 429 and 5xx are worth another try, the rest is not.
        raise (RuntimeError if e.code == 429 or e.code >= 500 else FatalAPIError)(msg) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise RuntimeError(f"network: {e}") from None
    answer, info = parse_response(res)
    info["duration_ms"] = 1000 * (time.monotonic() - t0)
    return answer, info
