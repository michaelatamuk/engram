"""Answer a question from the index, with and without streaming."""

from __future__ import annotations

from ...config import Settings
from ...core import prompt as core_prompt
from ...log import get
from ...providers import llm
from ...store.sqlite.insights import queries as query_store
from ..clock import now
from ..retrieval.search.budget import take_model_call
from ..retrieval.search.hybrid import _search

log = get("application.answers")


def _answer_system(cfg: Settings) -> str:
    extra: list[str] = []
    if cfg.answer_length == "short":
        extra.append("Keep the answer under three sentences.")
    elif cfg.answer_length == "long":
        extra.append("Explain the reasoning in a few short paragraphs.")
    if cfg.answer_language != "auto":
        extra.append(f"Answer in {cfg.answer_language}.")
    return core_prompt.SYSTEM + ("\n" + " ".join(extra) if extra else "")


def answer(
    conn,
    cfg: Settings,
    question: str,
    k: int = 6,
    history: list[dict] | None = None,
) -> dict:
    hits = _search(conn, cfg, question, k=k)
    try:
        query_store.log_query(conn, now(), question, "answer", len(hits))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("could not log the question: %s", exc)

    if not hits:
        return {"answer": core_prompt.NO_ANSWER, "sources": []}

    if not take_model_call():
        return {
            "answer": (
                "This question used its model budget. Try a shorter question "
                "or raise Model calls per question in Settings."
            ),
            "sources": [],
        }

    text = llm.chat(
        _answer_system(cfg),
        core_prompt.build_prompt(question, hits, core_prompt.new_nonce(), history),
        cfg,
        purpose="answer",
    )
    return {
        "answer": text,
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "cosine": hit["cosine"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }


def answer_stream(
    conn,
    cfg: Settings,
    question: str,
    k: int = 6,
    history: list[dict] | None = None,
):
    """Yield NDJSON-ready events: sources, deltas, then done or error."""
    hits = _search(conn, cfg, question, k=k)

    try:
        query_store.log_query(conn, now(), question, "answer", len(hits))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("could not log the question: %s", exc)

    yield {
        "type": "sources",
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "start": hit["start"],
                "end": hit["end"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }

    if not hits:
        yield {"type": "delta", "text": core_prompt.NO_ANSWER}
        yield {"type": "done"}
        return

    prompt = core_prompt.build_prompt(
        question, hits, core_prompt.new_nonce(), history
    )
    if not take_model_call():
        yield {
            "type": "error",
            "error": "This question used its model budget. Raise it in Settings.",
        }
        return
    try:
        for delta in llm.chat_stream(_answer_system(cfg), prompt, cfg):
            yield {"type": "delta", "text": delta}
    except Exception as exc:  # noqa: BLE001 - report, do not break the stream
        yield {"type": "error", "error": str(exc)}
        return

    yield {"type": "done"}
