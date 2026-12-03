"""Command line entry point; the implementation is split by domain."""

from __future__ import annotations

from .app import _connect, _reconfigure_streams, main
from .parser import build_parser

__all__ = ["_connect", "_reconfigure_streams", "build_parser", "main"]
