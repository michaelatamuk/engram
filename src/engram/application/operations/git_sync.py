"""Safe git status and sync actions for the vault."""

from __future__ import annotations

import subprocess

from ...config import Settings
from ...core.errors import EngramError


def _git(cfg: Settings, *args: str, timeout: int = 60) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(cfg.vault), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise EngramError("git is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise EngramError("git timed out") from exc
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise EngramError(message or f"git {args[0]} failed")
    return result.stdout.strip()


def _repo(cfg: Settings) -> bool:
    try:
        return _git(cfg, "rev-parse", "--is-inside-work-tree") == "true"
    except EngramError:
        return False


def status(cfg: Settings) -> dict:
    if not _repo(cfg):
        return {
            "enabled": False,
            "branch": "",
            "remote": "",
            "changed": [],
            "ahead": 0,
            "behind": 0,
        }
    branch = _git(cfg, "branch", "--show-current")
    remotes = _git(cfg, "remote").splitlines()
    changed = [
        line[3:]
        for line in _git(
            cfg, "status", "--porcelain", "--", "."
        ).splitlines()
        if line.strip()
    ]
    ahead = behind = 0
    try:
        counts = _git(
            cfg, "rev-list", "--left-right", "--count", "HEAD...@{upstream}"
        )
        ahead, behind = (int(value) for value in counts.split())
    except (EngramError, ValueError):
        pass
    return {
        "enabled": True,
        "branch": branch,
        "remote": remotes[0] if remotes else "",
        "changed": changed,
        "ahead": ahead,
        "behind": behind,
    }


def commit(cfg: Settings, message: str = "") -> dict:
    if not _repo(cfg):
        raise EngramError("the vault is not a git repository")
    note = message.strip() or "engram: sync"
    _git(cfg, "add", "-A", "--", ".")
    if not _git(cfg, "status", "--porcelain", "--", "."):
        return {"committed": False, "message": note, "status": status(cfg)}
    _git(cfg, "commit", "-m", note, "--", ".")
    return {"committed": True, "message": note, "status": status(cfg)}


def pull(cfg: Settings) -> dict:
    if not _repo(cfg):
        raise EngramError("the vault is not a git repository")
    output = _git(cfg, "pull", "--ff-only")
    return {"output": output, "status": status(cfg)}


def push(cfg: Settings) -> dict:
    if not _repo(cfg):
        raise EngramError("the vault is not a git repository")
    output = _git(cfg, "push")
    return {"output": output, "status": status(cfg)}


def sync(cfg: Settings, message: str = "") -> dict:
    if not _repo(cfg):
        raise EngramError("the vault is not a git repository")
    saved = commit(cfg, message)
    pulled = _git(cfg, "pull", "--ff-only")
    pushed = _git(cfg, "push")
    return {
        "committed": saved["committed"],
        "pull": pulled,
        "push": pushed,
        "status": status(cfg),
    }
