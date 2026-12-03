# config

Configuration is the only layer that reads the environment. It has three
parts:

```text
config/
  __init__.py       # re-exports Settings and load
  loader.py         # Settings dataclass and load()
  aliases.py        # alias map loaded from aliases.toml
  registry/         # the single settings registry (see registry/README.md)
```

`loader.py` turns the registry values and a few environment-only overrides
(`ENGRAM_DB`, `ENGRAM_RERANK`) into the frozen `Settings` object. New code
should import `Settings` and `load` from `engram.config`, not from
`loader.py`.

`aliases.py` is a separate concern: it reads the `aliases.toml` map that turns
codenames and typos into search terms.

`registry/` declares every setting once, grouped by the surface it configures.
Its README records the layout, the ordering rule and the public names.

The compatibility surface is intentionally small:

```python
from engram.config import Settings, load
from engram.config import registry
from engram.config import aliases
```

`config/registry/groups/` keeps one module per Settings UI group so the
registry code stays readable and the group order stays stable.
