"""Chat completion over any OpenAI-compatible endpoint."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from ...config import Settings
from ...core.errors import ModelUnavailable
from ..usage import _record


def chat(system: str, user: str, cfg: Settings, purpose: str = "chat") -> str:
    started = time.perf_counter()
    try:
        from openai import OpenAI
    except ImportError:
        text = _urllib_chat(cfg, system, user)
        _record(cfg, purpose, cfg.llm_model, system + "\n" + user, started)
        return text

    client = OpenAI(
        base_url=cfg.llm_base_url, api_key=cfg.llm_api_key, timeout=30, max_retries=0
    )
    try:
        response = client.chat.completions.create(
            model=cfg.llm_model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
    except Exception as exc:  # connection refused, auth, missing model
        raise ModelUnavailable(
            f"LLM call failed against {cfg.llm_base_url} (model {cfg.llm_model}): {exc}. "
            "Is the endpoint running? Set ENGRAM_LLM_BASE_URL / ENGRAM_LLM_MODEL, "
            "or use `engram find`."
        ) from exc

    usage = getattr(response, "usage", None)
    _record(
        cfg,
        purpose,
        cfg.llm_model,
        system + "\n" + user,
        started,
        int(getattr(usage, "prompt_tokens", 0) or 0),
        int(getattr(usage, "completion_tokens", 0) or 0),
    )
    return response.choices[0].message.content or ""


def _urllib_chat(cfg: Settings, system: str, user: str) -> str:
    payload = json.dumps(
        {
            "model": cfg.llm_model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        cfg.llm_base_url.rstrip("/") + "/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg.llm_api_key}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.load(response)
    except urllib.error.URLError as exc:
        raise ModelUnavailable(
            f"LLM endpoint unreachable ({cfg.llm_base_url}): {exc.reason}"
        ) from exc

    return data["choices"][0]["message"]["content"]


def chat_stream(system: str, user: str, cfg: Settings):
    """Yield text deltas. Without the SDK, emit the whole answer once."""
    started = time.perf_counter()
    try:
        from openai import OpenAI
    except ImportError:
        text = chat(system, user, cfg, purpose="answer")
        yield text
        return

    client = OpenAI(
        base_url=cfg.llm_base_url, api_key=cfg.llm_api_key, timeout=30, max_retries=0
    )
    try:
        stream = client.chat.completions.create(
            model=cfg.llm_model,
            temperature=0.2,
            stream=True,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception as exc:  # noqa: BLE001 - any failure is the same to the caller
        raise ModelUnavailable(
            f"LLM stream failed against {cfg.llm_base_url} (model {cfg.llm_model}): "
            f"{exc}. Is the endpoint running?"
        ) from exc
    _record(cfg, "answer", cfg.llm_model, system + "\n" + user, started)
