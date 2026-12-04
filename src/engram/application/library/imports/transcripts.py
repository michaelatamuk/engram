"""VTT and SRT transcripts become timestamped reading notes."""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path

from ....config import Settings
from ...content.notes.write import write_note
from .common import note, path_for, stamp

_TIMECODE = re.compile(
    r"(?:(?P<h>\d{1,2}):)?(?P<m>\d{1,2}):(?P<s>\d{2})[.,](?P<ms>\d{3})?"
)


def _seconds(value: str) -> int:
    match = _TIMECODE.search(value)
    if not match:
        return 0
    return (
        int(match.group("h") or 0) * 3600
        + int(match.group("m")) * 60
        + int(match.group("s"))
    )


def _clock(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _cues(text: str) -> list[tuple[int, str]]:
    cues: list[tuple[int, str]] = []
    blocks = re.split(r"\r?\n\r?\n+", text.strip())
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].upper().startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        if "-->" not in lines[0]:
            if lines[0].isdigit() and len(lines) > 1 and "-->" in lines[1]:
                lines = lines[1:]
            else:
                continue
        timing = lines[0]
        body = " ".join(lines[1:])
        body = re.sub(r"<[^>]+>", "", unescape(body)).strip()
        if body:
            cues.append((_seconds(timing), body))
    return cues


def import_transcript(cfg: Settings, path: Path) -> dict:
    """Turn a VTT/SRT transcript into a timestamped reading note."""
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    cues = _cues(text)
    if not cues:
        raise RuntimeError("no cues found in the transcript")
    title = (
        path.stem.replace("-", " ").replace("_", " ").strip() or "Transcript"
    )
    body = f"# {title}\n\n"
    for seconds, cue in cues:
        body += f"**[{_clock(seconds)}]** {cue}\n\n"
    front = {
        "title": title,
        "saved": stamp(),
        "status": "unread",
        "source_type": "transcript",
        "tags": ["reading", "transcript"],
    }
    rel = path_for("reading", title, data)
    write_note(cfg, rel, note(front, body))
    return {"imported": 1, "cues": len(cues)}
