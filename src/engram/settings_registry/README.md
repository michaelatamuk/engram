# settings_registry

The single registry of settings. Every CLI command, HTTP endpoint and GUI
control reads the same declarations, so labels, ranges, defaults and help text
cannot drift between surfaces.

`settings.toml` in `ENGRAM_HOME` is the storage. Precedence is defaults <
file < environment, and environment-locked values refuse writes.

## Layout

```text
settings_registry/
  __init__.py       # re-exports the old flat module's public names
  types.py          # Setting, SettingError, _home_path
  registry.py       # SETTINGS, lookups, resolve/dump/parse/write/remove/backup,
                    # settings_file, validation and describe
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

Each group module only imports `Setting` from `..types`; the aggregation and
all file/environment behavior live in `registry.py`. `groups/__init__.py` is a
convenience facade and is not part of the import cycle.

## Compatibility

`from engram import settings_registry as settings` and
`from engram.settings_registry import SETTINGS` keep working:
`__init__.py` re-exports the public names of the old flat module, including
`Setting`, `SettingError`, `SETTINGS`, `BY_KEY`, `BY_FIELD`, `GROUPS`,
`SECRET_KEYS`, `RESTART_FIELDS`, `resolve`, `dump`, `parse_document`,
`parse_value`, `read_file`, `file_values`, `write`, `remove`, `backup`,
`settings_file` and `describe`. The private helpers `_toml_value` and
`_group_prefix` remain private in `registry.py`.
