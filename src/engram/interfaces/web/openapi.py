"""A small OpenAPI document generated from the Pydantic response models."""

from __future__ import annotations

from .schemas import MODELS


def _components() -> dict:
    schemas: dict = {}
    for name, model in MODELS.items():
        schema = model.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        definitions = schema.pop("$defs", {})
        schemas[name] = schema
        schemas.update(definitions)
    return schemas


def _response(name: str) -> dict:
    return {
        "200": {
            "description": "OK",
            "content": {
                "application/json": {
                    "schema": {"$ref": f"#/components/schemas/{name}"}
                }
            },
        }
    }


def document() -> dict:
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "engram",
            "version": "0.1.0",
            "description": "Local-first knowledge base with cited answers.",
        },
        "paths": {
            "/api/health": {"get": {"responses": _response("Health")}},
            "/api/stats": {"get": {"responses": _response("Stats")}},
            "/api/search": {
                "get": {
                    "parameters": [
                        {
                            "name": "q",
                            "in": "query",
                            "required": True,
                            "schema": {"type": "string"},
                        }
                    ],
                    "responses": _response("SearchResponse"),
                }
            },
            "/api/note": {
                "get": {
                    "parameters": [
                        {
                            "name": "path",
                            "in": "query",
                            "required": True,
                            "schema": {"type": "string"},
                        }
                    ],
                    "responses": _response("NoteResponse"),
                }
            },
            "/api/reading": {"get": {"responses": _response("ReadingResponse")}},
            "/api/highlights": {
                "get": {"responses": _response("HighlightsResponse")}
            },
            "/api/reviews/due": {
                "get": {"responses": _response("ReviewsResponse")}
            },
            "/api/settings": {
                "get": {"responses": _response("SettingsResponse")}
            },
        },
        "components": {"schemas": _components()},
    }
