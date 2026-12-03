"""Base models, probes and primitive aliases shared by every domain."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Model(BaseModel):
    model_config = ConfigDict(extra="allow")


class Body(BaseModel):
    model_config = ConfigDict(extra="allow")


class Error(Model):
    error: str


# --------------------------------------------------------------- probes
class Healthz(Model):
    ok: bool


class Readyz(Model):
    ready: bool
    checks: dict[str, bool]
    files: int
    passages: int


class Csrf(Model):
    token: str


# ------------------------------------------------------------ primitives
PropertyValue = str | list[str]
TypedPropertyValue = str | int | float | bool | list[str] | None


__all__ = [
    "Body",
    "Csrf",
    "Error",
    "Healthz",
    "Model",
    "PropertyValue",
    "Readyz",
    "TypedPropertyValue",
]
