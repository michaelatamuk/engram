"""Speech to text through an OpenAI-compatible endpoint."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
import uuid

from ...config import Settings
from ...core.errors import ModelUnavailable
from ..usage import _record


def transcribe(audio: bytes, filename: str, cfg: Settings) -> str:
    """Speech to text through an OpenAI-compatible /audio/transcriptions."""
    started = time.perf_counter()
    try:
        from openai import OpenAI
    except ImportError:
        text = _urllib_transcribe(audio, filename, cfg)
        _record(cfg, "transcribe", cfg.stt_model, filename, started)
        return text

    client = OpenAI(
        base_url=cfg.llm_base_url, api_key=cfg.llm_api_key, timeout=60, max_retries=0
    )
    try:
        response = client.audio.transcriptions.create(
            model=cfg.stt_model,
            file=(filename, audio),
        )
    except Exception as exc:  # noqa: BLE001 - one message for every failure
        raise ModelUnavailable(
            f"transcription failed against {cfg.llm_base_url} "
            f"(model {cfg.stt_model}): {exc}. Set ENGRAM_STT_MODEL or type the note."
        ) from exc

    _record(cfg, "transcribe", cfg.stt_model, filename, started)
    value: object = getattr(response, "text", None)
    if value is None and isinstance(response, dict):
        value = response.get("text")
    return str(value or "").strip()


def _urllib_transcribe(audio: bytes, filename: str, cfg: Settings) -> str:
    boundary = "----engram" + uuid.uuid4().hex
    body = b"".join(
        [
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="model"\r\n\r\n',
            cfg.stt_model.encode() + b"\r\n",
            f"--{boundary}\r\n".encode(),
            (
                'Content-Disposition: form-data; name="file"; '
                f'filename="{filename}"\r\n'
            ).encode(),
            b"Content-Type: application/octet-stream\r\n\r\n",
            audio,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    request = urllib.request.Request(
        cfg.llm_base_url.rstrip("/") + "/audio/transcriptions",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Authorization": f"Bearer {cfg.llm_api_key}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.load(response)
    except urllib.error.URLError as exc:
        raise ModelUnavailable(
            f"transcription endpoint unreachable ({cfg.llm_base_url}): {exc.reason}"
        ) from exc
    return str(data.get("text") or "").strip()
