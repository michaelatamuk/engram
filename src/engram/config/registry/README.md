# registry

The single registry of settings. Every CLI command, HTTP endpoint and GUI
control reads the same declarations, so labels, ranges, defaults and help text
cannot drift between surfaces.

`settings.toml` in `ENGRAM_HOME` is the storage. Precedence is defaults <
file < environment, and environment-locked values refuse writes.

## Layout

```text
config/registry/
  __init__.py       # re-exports the registry's public names
  types.py          # Setting, SettingError, _home_path
  registry.py       # the catalog: SETTINGS, GROUPS, BY_KEY, BY_FIELD,
                    # SECRET_KEYS, RESTART_FIELDS, version and file name
  values.py         # settings_file, parse_value, parse_document, read_file,
                    # resolve, file_values
  write.py          # _toml_value, _group_prefix, dump, write, backup, remove
  describe.py       # describe
  groups/
    __init__.py     # re-exports the group constants
    appearance.py   # APPEARANCE_SETTINGS
    search.py       # SEARCH_SETTINGS
    answers.py      # ANSWERS_SETTINGS
    notes.py        # NOTES_SETTINGS
    memory.py       # MEMORY_SETTINGS
    privacy.py      # PRIVACY_SETTINGS
    server.py       # SERVER_SETTINGS
    meaning.py      # MEANING_SETTINGS ("How meaning is compared")
```

`registry.py` concatenates the group tuples in the order of `GROUPS`. That
order is the order of the Settings page, so add a new group module, import it
in `registry.py`, and place it where the surface should show it.

Each group module only imports `Setting` from `..types`. `registry.py` only
declares the catalog; `values.py` parses and resolves values, `write.py`
renders and mutates the file, and `describe.py` builds the Settings page data.
The package `__init__.py` imports from those concrete modules, so the dependency
direction is `registry < values < write` and never back. `groups/__init__.py`
is a convenience facade and is not part of the import cycle.

## Compatibility

`from engram.config import registry` and
`from engram.config.registry import SETTINGS` are the public paths.
`__init__.py` re-exports the registry's public names, including `Setting`,
`SettingError`, `SETTINGS`, `BY_KEY`, `BY_FIELD`, `GROUPS`, `SECRET_KEYS`,
`RESTART_FIELDS`, `resolve`, `dump`, `parse_document`, `parse_value`,
`read_file`, `file_values`, `write`, `remove`, `backup`, `settings_file` and
`describe`. The private helpers `_toml_value` and `_group_prefix` remain
private in `write.py`.
