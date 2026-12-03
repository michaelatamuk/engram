"""Structural guards for the ``src/engram`` and ``web/src/components`` layout.

A folder that holds a single module is a layer without a domain: it makes
imports longer without grouping anything. Keep such modules flat instead. The
same rule catches an empty folder left behind by a move.

The web components follow the same rule so a feature folder always groups at
least a pair of related modules. The sibling-domain direction inside
``engram.application`` is enforced by the import-linter contracts in
``pyproject.toml``; this test only checks the cheap structural facts that do
not need the import graph.
"""

from __future__ import annotations

import ast
import unittest
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "engram"
WEB_COMPONENTS = ROOT / "web" / "src" / "components"
WEB_SUFFIXES = {".ts", ".tsx"}
IGNORED_DIRS = {"__pycache__", "dist"}
IGNORED_FILES = {"__init__.py"}


def _children(directory: Path) -> list[Path]:
    return [child for child in directory.iterdir() if child.name not in IGNORED_DIRS]


def _subdirectories(directory: Path) -> list[Path]:
    return sorted(child for child in _children(directory) if child.is_dir())


def _modules(directory: Path) -> list[Path]:
    return sorted(
        child
        for child in _children(directory)
        if child.is_file() and child.suffix == ".py" and child.name not in IGNORED_FILES
    )


def _walk(directory: Path = SRC) -> Iterator[Path]:
    yield directory
    for child in _subdirectories(directory):
        yield from _walk(child)


def _absolute_imports(path: Path) -> Iterator[str]:
    """Yield the absolute module names an ``application`` file imports."""
    package = "engram." + ".".join(
        path.relative_to(SRC).with_suffix("").parts[:-1]
    )
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".")
                base = parts[: len(parts) - (node.level - 1)]
            else:
                base = []
            if node.module:
                base = [*base, node.module]
            yield ".".join(base)


class LayoutTest(unittest.TestCase):
    def test_no_single_module_leaf_folders(self):
        offenders = []
        for directory in _walk():
            if _subdirectories(directory):
                continue
            modules = _modules(directory)
            if len(modules) == 1:
                relative = directory.relative_to(SRC)
                offenders.append(f"{relative}/{modules[0].name}")
        self.assertEqual(
            offenders,
            [],
            "a leaf folder must hold 0 or at least 2 modules; "
            "keep a single module next to its owner instead: "
            + ", ".join(offenders),
        )

    def test_no_empty_directories(self):
        empty = [
            str(directory.relative_to(SRC))
            for directory in _walk()
            if not _children(directory)
        ]
        self.assertEqual(empty, [], "empty folders left behind: " + ", ".join(empty))

    def test_web_component_folders_hold_at_least_two_modules(self):
        offenders = []
        for directory in WEB_COMPONENTS.rglob("*"):
            if not directory.is_dir() or directory.name in IGNORED_DIRS:
                continue
            if any(child.is_dir() for child in _children(directory)):
                continue
            modules = [
                child
                for child in _children(directory)
                if child.is_file() and child.suffix in WEB_SUFFIXES
            ]
            if len(modules) == 1:
                offenders.append(
                    f"{directory.relative_to(WEB_COMPONENTS)}/{modules[0].name}"
                )
        self.assertEqual(
            offenders,
            [],
            "a component folder must hold at least 2 modules; "
            "keep a single component next to its owner instead: "
            + ", ".join(offenders),
        )

    def test_application_does_not_import_the_facade(self):
        offenders = []
        for path in sorted((SRC / "application").rglob("*.py")):
            for module in _absolute_imports(path):
                forbidden = (
                    module == "engram.api"
                    or module.startswith("engram.api.")
                    or module == "engram.interfaces"
                    or module.startswith("engram.interfaces.")
                )
                if forbidden:
                    offenders.append(f"{path.relative_to(SRC)} -> {module}")
        self.assertEqual(
            offenders,
            [],
            "application must not import the api facade or interfaces: "
            + ", ".join(offenders),
        )
