"""Public facade for the application use cases.

Interfaces (CLI, web, MCP) import from here. The implementation lives in
``engram.application`` and is re-exported so older import paths keep working.
"""

from __future__ import annotations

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
from .application.content.notes.daily import (  # noqa: F401
    daily_note,
    save_template,
    template_content,
    templates,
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
    propose_memory,
    propose_memory_forget,
    propose_write,
    reject_proposal,
)
from .application.knowledge.calendar import calendar_ics  # noqa: F401
from .application.knowledge.calendar_feed import (  # noqa: F401
    calendar_feed_status,
    check_calendar_feed,
    create_calendar_feed,
    revoke_calendar_feed,
)
from .application.knowledge.digest import (  # noqa: F401
    DIGEST_DIR,
    _active_projects,
    _digest_paths,
    _on_this_day,
    _open_tasks,
    _saved_matches,
    _serendipity,
    digest,
    render_digest,
    write_digest,
)
from .application.knowledge.entities import (  # noqa: F401
    entities,
    evaluate_entities,
    memory,
    rebuild_entities,
)
from .application.knowledge.graph import graph  # noqa: F401
from .application.knowledge.hygiene import report as hygiene  # noqa: F401
from .application.knowledge.links import (  # noqa: F401
    _link_index,
    backlinks,
    broken_links,
    neighbourhood,
    outgoing,
)
from .application.knowledge.notify import notify_text  # noqa: F401
from .application.knowledge.personal import (  # noqa: F401
    forget_fact,
    recall_facts,
    remember_fact,
    why_fact,
)
from .application.knowledge.personal_io import (  # noqa: F401
    export_facts,
    import_facts,
)
from .application.knowledge.personal_review import (  # noqa: F401
    confirm_fact,
    duplicate_facts,
    merge_facts,
    stale_facts,
)
from .application.knowledge.task_actions import complete_task  # noqa: F401
from .application.knowledge.timeline import timeline  # noqa: F401
from .application.knowledge.weekly import (  # noqa: F401
    weekly_review,
    weekly_review_due,
)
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
from .application.library.email_capture import pull_email  # noqa: F401
from .application.library.email_schedule import (  # noqa: F401
    email_due,
    email_status,
    mark_email_pull,
)
from .application.library.imports import folder as tree_importer  # noqa: F401
from .application.library.imports.evernote import import_evernote  # noqa: F401
from .application.library.imports.folder import import_folder  # noqa: F401
from .application.library.imports.html_notes import import_html_notes  # noqa: F401
from .application.library.imports.roam import import_roam  # noqa: F401
from .application.library.imports.feeds import refresh_feed  # noqa: F401
from .application.library.imports.sources import import_source  # noqa: F401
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
from .application.operations.agents import activity as agent_activity  # noqa: F401
from .application.operations.agents import summary as agent_summary  # noqa: F401
from .application.operations.backup import (  # noqa: F401
    backup,
    export_digest,
    export_note,
    export_site_bytes,
    export_vault_bytes,
    restore,
)
from .application.operations.feedback import (  # noqa: F401
    EXTRACT_PROMPT,
    VERIFY_PROMPT,
    extract_table,
    feedback_questions,
    record_feedback,
    verify_answer,
)
from .application.operations.git_sync import (
    commit as git_commit,  # noqa: F401
)
from .application.operations.git_sync import (
    pull as git_pull,  # noqa: F401
)
from .application.operations.git_sync import (
    push as git_push,  # noqa: F401
)
from .application.operations.git_sync import (
    status as git_status,  # noqa: F401
)
from .application.operations.git_sync import (
    sync as git_sync,  # noqa: F401
)
from .application.operations.jobs import (  # noqa: F401
    _job_update,
    _run_reindex,
    job,
    start_reindex,
)
from .application.operations.mcp_tokens import (  # noqa: F401
    bump_mcp_call,
    create_token,
    list_tokens,
    resolve_token,
    revoke_token,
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
from .application.operations.shares import (  # noqa: F401
    create_share,
    list_shares,
    resolve_share,
    revoke_share,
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
    cache,
    matches,
    search,
)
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
from .core.text.slug import slugify  # noqa: F401
from .log import get
from .parse import SUPPORTED, Document, frontmatter, read_document  # noqa: F401
from .parse.documents import evernote as enex_importer  # noqa: F401
from .store import sqlite, vectors  # noqa: F401

log = get("api")

history = _notes.history
tags = _notes.tags
