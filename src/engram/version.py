"""Version helpers shared by the CLI and the evaluation harness."""

from __future__ import annotations

import subprocess
from pathlib import Path

from . import __version__


def git_sha() -> str:
    """Short commit when running from a checkout; unknown once installed."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def version_string() -> str:
    return f"engram {__version__} ({git_sha()})"
