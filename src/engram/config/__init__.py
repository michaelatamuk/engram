"""Configuration: the settings object, its loader and the setting registry.

``engram.config`` is the only package that reads the environment. The
``Settings`` dataclass and ``load`` live in ``loader.py``; the declarations,
lookups and file helpers live in ``registry/``; the alias map lives in
``aliases.py``.
"""

from __future__ import annotations

from .loader import Settings, load

__all__ = ["Settings", "load"]
