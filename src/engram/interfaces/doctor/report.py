"""Turn doctor checks into a severity and printable lines."""

from __future__ import annotations

from .checks import FAIL, OK, WARN, Check


def worst(checks: list[Check]) -> str:
    if any(check.status == FAIL for check in checks):
        return FAIL
    if any(check.status == WARN for check in checks):
        return WARN
    return OK


def format_checks(checks: list[Check]) -> list[str]:
    width = max(len(check.name) for check in checks)
    return [
        f"{check.name:<{width}}  {check.status:<4}  {check.detail}"
        for check in checks
    ]
