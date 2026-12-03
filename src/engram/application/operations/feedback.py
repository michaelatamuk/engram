"""Answer feedback, verification and field extraction."""

from __future__ import annotations

import json

from ...config import Settings
from ...parse import read_document
from ...providers import llm
from ...store.sqlite.insights import feedback as feedback_store
from ..clock import now

VERIFY_PROMPT = """You check whether an answer is supported by its sources.

List the sentences that are NOT supported by the sources, one per line,
copied exactly. If every sentence is supported, reply with the single word NONE.
Do not explain."""

EXTRACT_PROMPT = """Extract the requested fields from the passage.

Reply with JSON only, one object with exactly these keys: {keys}.
Each value must be a short quote from the passage, or "N/A" when absent."""


def record_feedback(conn, question: str, useful: bool, sources: list) -> None:
    feedback_store.add_feedback(
        conn, now(), question, useful, json.dumps(sources, ensure_ascii=False)
    )
    conn.commit()


def feedback_questions(conn) -> list[dict]:
    """Useful answers become candidate real eval questions."""
    questions: list[dict] = []
    for row in feedback_store.useful_questions(conn):
        sources = json.loads(row["sources"]) or []
        if not sources:
            continue
        questions.append(
            {"q": row["question"], "expect": str(sources[0].get("path", ""))}
        )
    return questions


def verify_answer(cfg: Settings, answer: str, hits: list[dict]) -> dict:
    sources = "\n\n".join(
        f"[{index}] {hit['text'][:800]}"
        for index, hit in enumerate(hits, start=1)
    )
    reply = llm.chat(
        VERIFY_PROMPT,
        f"Answer:\n{answer}\n\nSources:\n{sources}",
        cfg,
        purpose="verify",
    )

    if reply.strip().upper().startswith("NONE"):
        return {"unsupported": []}

    lines = [line.strip(" -•\t") for line in reply.splitlines() if line.strip()]
    return {"unsupported": lines[:10]}


def _first_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def extract_table(cfg: Settings, paths: list[str], columns: list[str]) -> dict:
    rows: list[dict] = []
    for path in paths:
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue

        answer = llm.chat(
            EXTRACT_PROMPT.format(keys=", ".join(columns)),
            f"Passage:\n{document.text[:4000]}",
            cfg,
            purpose="extract",
        )
        values = _first_json(answer)
        rows.append(
            {
                "path": path,
                "values": {
                    column: str(values.get(column, "N/A"))[:300] for column in columns
                },
            }
        )

    return {"columns": columns, "rows": rows}
