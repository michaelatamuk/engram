"""Error taxonomy.

Every error carries one sentence a user can act on. They subclass
``RuntimeError`` so existing call sites that catch ``RuntimeError`` keep
working while the codebase migrates.
"""

from __future__ import annotations


class EngramError(RuntimeError):
    """Base class for everything this project raises on purpose."""


class ConfigError(EngramError):
    """A setting is missing, malformed, or contradicts another setting."""


class VaultMissing(EngramError):
    """The vault path does not exist or is not a directory."""


class IndexStale(EngramError):
    """The index was built with a different model or schema."""


class ModelUnavailable(EngramError):
    """An embedding or chat endpoint could not be reached."""


class Conflict(EngramError):
    """A write lost a race: the file changed since it was read."""
