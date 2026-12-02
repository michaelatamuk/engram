"""Chat completion over any OpenAI-compatible endpoint."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from ..config import Settings
from ..core.errors import ModelUnavailable


def chat(system: str, user: str, cfg: Settings) -> str:
    try:
        from openai import OpenAI
    except ImportError:
        return _urllib_chat(cfg, system, user)

    client = OpenAI(base_url=cfg.llm_base_url, api_key=cfg.llm_api_key)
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
