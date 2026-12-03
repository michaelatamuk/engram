"""Public facade for the application use cases.

Interfaces (CLI, web, MCP) import from here. The implementation lives in
``engram.application`` and is re-exported so older import paths keep working.
"""

from __future__ import annotations

import hashlib  # noqa: F401
import json  # noqa: F401
import re  # noqa: F401
import threading  # noqa: F401
import urllib.error  # noqa: F401
import urllib.request  # noqa: F401
import uuid  # noqa: F401
from datetime import UTC, datetime, timedelta  # noqa: F401
from pathlib import Path  # noqa: F401

import yaml  # noqa: F401

from .application.clock import now as now  # noqa: F401
from .application.content import notes as _notes
from .application.content.indexing import (  # noqa: F401
    _CHECKED,
    ENTITY_PROMPT,
    EXCLUDED_PARTS,
    STARTER_NOTE,
    _ingest,
    ensure_vault,
    ingest,
    reanchor_highlights,
)
from .application.content.indexing import INGEST_LOCK as _INGEST_LOCK  # noqa: F401
from .application.content.indexing import check_model as _check_model  # noqa: F401
from .application.content.indexing import ensure_model as _ensure_model  # noqa: F401
from .application.content.indexing import entity_names as _entity_names  # noqa: F401
from .application.content.indexing import floor_score as _floor  # noqa: F401
from .application.content.indexing import index_file as _index_path  # noqa: F401
from .application.content.indexing import index_highlight as _index_highlight  # noqa: F401
from .application.content.indexing import model_key as _model_key  # noqa: F401
from .application.content.indexing import record_entities as _record_entities  # noqa: F401
from .application.content.indexing import record_event as _record_event  # noqa: F401
from .application.content.indexing import refresh_salience as _refresh_salience  # noqa: F401
from .application.content.notes import (  # noqa: F401
    _remember_undo,
    bulk_notes,
    delete_note,
    rename_note,
    resolve_note,
    restore_revision,
    set_property,
    set_tags,
    trashed,
    undelete,
    undo_bulk,
    write_note,
)
from .application.content.properties import (  # noqa: F401
    _migrate_property,
    note_list,
    parse_property_filters,
    properties_of,
    property_schema,
    save_property_schema,
    schema_path,
)
from .application.curation.contradictions import (  # noqa: F401
    CONTRADICTION_PROMPT,
    contradictions,
    evaluate_contradictions,
    judge_contradiction,
)
from .application.curation.proposals import (  # noqa: F401
    _add,
    _already_linked,
    _apply,
    _signature,
    accept_proposal,
    proposals,
    propose,
    reject_proposal,
)
from .application.knowledge.digest import (  # noqa: F401
    DIGEST_DIR,
    _active_projects,
    _digest_paths,
    _on_this_day,
    _open_tasks,
    _saved_matches,
    _serendipity,
    render_digest,
    write_digest,
)
from .application.knowledge.digest import digest as _digest
from .application.knowledge.entities import (  # noqa: F401
    entities,
    evaluate_entities,
    memory,
    rebuild_entities,
)
from .application.knowledge.graph import graph  # noqa: F401
from .application.knowledge.links import (  # noqa: F401
    _link_index,
    backlinks,
    broken_links,
    neighbourhood,
    outgoing,
)
from .application.knowledge.timeline import timeline  # noqa: F401
from .application.library.captures import (  # noqa: F401
    ATTACHMENT_LIMIT,
    ATTACHMENT_SUFFIXES,
    AUDIO_SUFFIXES,
    NOTE_SUFFIXES,
    NOTE_UPLOAD_LIMIT,
    _front_matter,
    _unique_note_path,
    add_capture,
    attachment_file,
    capture_url,
    import_audio,
    import_audio_data,
    safe_filename,
    save_attachment,
    triage,
    upload_note,
)
from .application.library.imports import folder as tree_importer  # noqa: F401
from .application.library.imports.evernote import import_evernote  # noqa: F401
from .application.library.imports.folder import import_folder  # noqa: F401
from .application.library.reading import (  # noqa: F401
    add_highlight,
    add_review,
    answer_review,
    due_reviews,
    export_highlight,
    highlight_all,
    highlight_to_note,
    import_readwise,
    list_highlights,
    pdf_file,
    pdf_pages,
    reading_items,
    remove_highlight,
    save_reading,
    set_reading_status,
)
from .application.operations.activity import note_viewed  # noqa: F401
from .application.operations.backup import (  # noqa: F401
    backup,
    export_digest,
    export_note,
    export_vault_bytes,
    restore,
)
from .application.operations.feedback import (  # noqa: F401
    EXTRACT_PROMPT,
    VERIFY_PROMPT,
    _first_json,
    extract_table,
    feedback_questions,
    record_feedback,
    verify_answer,
)
from .application.operations.jobs import (  # noqa: F401
    _job_update,
    _run_reindex,
    job,
    start_reindex,
)
from .application.operations.settings import (  # noqa: F401
    _settings_event,
    export_settings,
    health,
    import_settings,
    model_usage,
    reset_all_settings,
    reset_setting,
    settings_described,
    settings_impact,
    test_connection,
    update_settings,
)
from .application.operations.status import (  # noqa: F401
    _reachable,
    readyz,
    stats,
)
from .application.research import (  # noqa: F401
    RESEARCH_DIR,
    add_saved_search,
    remove_saved_search,
    run_research,
    saved_searches,
)
from .application.retrieval.answers import (  # noqa: F401
    _answer_system,
    answer,
    answer_stream,
)
from .application.retrieval.related import related  # noqa: F401
from .application.retrieval.search import (  # noqa: F401
    _MODEL_STATE,
    VectorCache,
    _as_matrix,
    _cache,
    _search,
    _search_variants,
    cache,
    matches,
    search,
)
from .application.retrieval.search import start_model_query as _start_model_query  # noqa: F401
from .application.retrieval.search import take_model_call as _take_model_call  # noqa: F401
from .config import Settings  # noqa: F401
from .core import chunk as core_chunk  # noqa: F401
from .core import links as core_links  # noqa: F401
from .core import prompt as core_prompt  # noqa: F401
from .core import simhash as core_simhash  # noqa: F401
from .core.errors import Conflict, EngramError, IndexStale  # noqa: F401
from .core.text.properties import (  # noqa: F401
    PROPERTY_TYPES,
    RESERVED_META,
    coerce_property,
)
from .core.text.properties import flat_values as _flat_values  # noqa: F401
from .core.text.properties import property_rows as _property_rows  # noqa: F401
from .core.text.slug import (
    _SLUG,  # noqa: F401
    slugify,
)
from .log import get
from .parse import SUPPORTED, Document, frontmatter, read_document  # noqa: F401
from .parse import url as url_reader  # noqa: F401
from .parse.documents import evernote as enex_importer  # noqa: F401
from .providers import llm  # noqa: F401
from .store import sqlite, vectors  # noqa: F401

log = get("api")
_now = now
_slug = slugify

# Deprecated Python names. The HTTP aliases live in the routers and point at
# the same handlers; these keep older imports working.
annotate = add_highlight
list_annotations = list_highlights
remove_annotation = remove_highlight
reanchor_annotations = reanchor_highlights

history = _notes.history
tags = _notes.tags
digest = _digest
