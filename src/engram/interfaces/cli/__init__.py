"""Command line entry point; the implementation is split by domain."""

from __future__ import annotations

from .app import main
from .parser import build_parser
from .runtime import _connect, _reconfigure_streams

__all__ = ["_connect", "_reconfigure_streams", "build_parser", "main"]
