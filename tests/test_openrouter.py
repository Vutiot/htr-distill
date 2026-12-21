import json

import pytest

from htr_distill.openrouter import FatalAPIError, build_payload, load_key, parse_response


def test_key_comes_from_the_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    env = tmp_path / ".env"
    with pytest.raises(FatalAPIError):
        load_key(env)
    env.write_text('# comment\nOTHER=1\nOPENROUTER_API_KEY="abc"\n', encoding="utf-8")
    assert load_key(env) == "abc"


def test_payload_puts_each_id_before_its_image(tmp_path):
    for i in ("a", "b"):
        (tmp_path / f"{i}.png").write_bytes(b"x")
    p = build_payload(["a", "b"], tmp_path, "m", "sys", "user", {}, "low")
    content = p["messages"][1]["content"]
    assert [c["type"] for c in content] == ["text", "text", "image_url", "text", "image_url"]
    assert "`a`" in content[1]["text"] and p["reasoning"] == {"effort": "low"}
    assert "reasoning" not in build_payload(["a"], tmp_path, "m", "s", "u", {}, None)


def test_parse_response():
    body = {"lines": [{"id": "a", "text": "Jean"}]}
    res = {
        "model": "x/y",
        "choices": [{"finish_reason": "stop", "message": {"content": f"```json\n{json.dumps(body)}\n```"}}],
        "usage": {"cost": 0.5, "completion_tokens": 7},
    }
    answer, info = parse_response(res)
    assert answer == body and info["cost_usd"] == 0.5 and info["usage"]["output_tokens"] == 7
    res["choices"][0]["finish_reason"] = "length"
    with pytest.raises(RuntimeError):
        parse_response(res)
    with pytest.raises(RuntimeError):
        parse_response({"error": {"message": "boom"}})
