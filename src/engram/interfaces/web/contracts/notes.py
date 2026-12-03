"""Note, link, property, schema and bulk models and their request bodies."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import ConfigDict, Field

from .common import Body, Model, PropertyValue, TypedPropertyValue


# ----------------------------------------------------------------- notes
class NoteResponse(Model):
    path: str
    text: str
    raw: str
    sha: str
    modified: str
    tags: list[str]
    title: str = ""
    url: str = ""
    author: str = ""
    status: str = ""


class Link(Model):
    src: str
    alias: str | None = None


class Outgoing(Model):
    dst: str
    anchor: str | None = None
    alias: str | None = None


class LinksResponse(Model):
    backlinks: list[Link]
    outgoing: list[Outgoing]


# ------------------------------------------------------------ properties
PropertyType = Literal[
    "text",
    "number",
    "date",
    "select",
    "multi-select",
    "checkbox",
    "url",
    "person",
]


class PropertyDef(Model):
    name: str
    type: PropertyType
    scope: str
    options: list[str]


class PropertyMigration(Model):
    name: str
    from_: str = Field(alias="from")
    to: str
    changed: int
    failed: list[str]

    model_config = ConfigDict(extra="allow", populate_by_name=True)


class NoteRow(Model):
    path: str
    created: str
    modified: str
    values: dict[str, PropertyValue]


class NotesListResponse(Model):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    notes: list[NoteRow]
    schema_: list[PropertyDef] = Field(alias="schema")


class NotePropertiesResponse(Model):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    schema_: list[PropertyDef] = Field(alias="schema")
    values: dict[str, PropertyValue]


class SchemaResponse(Model):
    properties: list[PropertyDef]


class SchemaSaveResponse(SchemaResponse):
    migration: list[PropertyMigration]


# ------------------------------------------------------------ mutations
class NoteWriteResponse(Model):
    path: str
    sha: str | None = None
    duplicate: bool | None = None


class RenameResponse(Model):
    path: str


class DeleteResponse(Model):
    trashed: str


class Revision(Model):
    sha: str
    created: str


class HistoryResponse(Model):
    items: list[Revision]


class TrashItem(Model):
    name: str
    path: str
    deleted: str


class TrashResponse(Model):
    items: list[TrashItem]


class TrashRestoreResponse(Model):
    path: str


class TagsSetResponse(Model):
    path: str
    sha: str | None = None


class BulkResponse(Model):
    changed: int
    undo: str


class UndoResponse(Model):
    restored: int


class PropertySetResponse(Model):
    path: str
    name: str
    value: TypedPropertyValue = None


class CaptureUrlResponse(Model):
    path: str | None = None
    duplicate: bool | None = None
    error: str | None = None


# ------------------------------------------------------------- requests
class NoteWriteRequest(Body):
    path: str | None = None
    content: str = ""
    tags: list[str] = Field(default_factory=list)
    expected_sha: str | None = None


class NoteRenameRequest(Body):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    from_: str = Field("", alias="from")
    to: str = ""


class NoteDeleteRequest(Body):
    path: str = ""


class NoteRestoreRequest(Body):
    path: str = ""
    sha: str = ""


class TrashRestoreRequest(Body):
    name: str = ""


class NoteTagsRequest(Body):
    path: str = ""
    tags: list[str] = Field(default_factory=list)


class NoteBulkRequest(Body):
    action: str = ""
    paths: list[str] = Field(default_factory=list)
    value: str = ""


class NoteUndoRequest(Body):
    undo: str = ""


class NotePropertyRequest(Body):
    path: str = ""
    name: str = ""
    value: Any = None


class SchemaSaveRequest(Body):
    properties: list[dict[str, Any]] | None = None


class CaptureUrlRequest(Body):
    url: str = ""
    tags: list[str] = Field(default_factory=list)


__all__ = [
    "BulkResponse",
    "CaptureUrlRequest",
    "CaptureUrlResponse",
    "DeleteResponse",
    "Link",
    "LinksResponse",
    "NoteBulkRequest",
    "NoteDeleteRequest",
    "NotePropertiesResponse",
    "NotePropertyRequest",
    "NoteRenameRequest",
    "NoteResponse",
    "NoteRow",
    "NoteTagsRequest",
    "NoteUndoRequest",
    "NoteWriteRequest",
    "NoteWriteResponse",
    "NotesListResponse",
    "Outgoing",
    "PropertyDef",
    "PropertyMigration",
    "PropertySetResponse",
    "PropertyType",
    "RenameResponse",
    "SchemaResponse",
    "SchemaSaveRequest",
    "SchemaSaveResponse",
    "TagsSetResponse",
    "UndoResponse",
]
