"""Audio capture: transcribe a recording into the inbox."""

from __future__ import annotations

from pathlib import Path

from ....config import Settings
from ....core.errors import EngramError
from ....providers import llm
from .capture import add_capture
from .uploads import ATTACHMENT_LIMIT

AUDIO_SUFFIXES = {".m4a", ".mp3", ".wav", ".webm", ".ogg", ".flac"}


def import_audio_data(
    cfg: Settings,
    filename: str,
    data: bytes,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix not in AUDIO_SUFFIXES:
        raise EngramError("audio must be m4a, mp3, wav, webm, ogg or flac")
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the recording is larger than 25 MB")
    text = llm.transcribe(data, filename, cfg)
    if not text:
        raise EngramError("the recording had no speech")
    return add_capture(
        cfg,
        text,
        source=f"audio:{filename}",
        tags=tags,
        title=title or Path(filename).stem,
    )


def import_audio(
    cfg: Settings,
    source: Path,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    """Transcribe a recording and put the text in the inbox."""
    if source.suffix.lower() not in AUDIO_SUFFIXES:
        raise EngramError("audio must be m4a, mp3, wav, webm, ogg or flac")
    return import_audio_data(
        cfg, source.name, source.read_bytes(), title=title, tags=tags
    )
