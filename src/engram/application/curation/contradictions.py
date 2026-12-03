"""Find and evaluate contradictions between mentions of one entity."""

from __future__ import annotations

from pathlib import Path

import yaml

from ...config import Settings
from ...log import get
from ...providers import llm
from ...store.sqlite import memory as memory_store

log = get("application.contradictions")

CONTRADICTION_PROMPT = """Do these two statements contradict each other?

Reply with one word: YES if they cannot both be true, NO otherwise.
Two statements about different things, or one vague and one precise, are NO."""


def judge_contradiction(cfg: Settings, left: str, right: str) -> bool:
    answer = llm.chat(
        CONTRADICTION_PROMPT,
        f"A: {left}\n\nB: {right}",
        cfg,
        purpose="contradiction",
    )
    return answer.strip().lower().startswith("yes")


def contradictions(conn, cfg: Settings, limit: int = 20) -> list[dict]:
    """Ask the model about pairs of mentions of the same entity.

    Snippets are opening lines, not full notes: this finds contradictions that
    are stated near the top of a note. Deeper comparison belongs to the
    reading view.
    """
    rows = conn.execute(
        """
        SELECT e.name AS name, COUNT(m.id) AS total
        FROM entities e
        JOIN mentions m ON m.entity_id = e.id
        GROUP BY e.id
        HAVING total >= 2
        ORDER BY total DESC
        LIMIT 10
        """
    ).fetchall()

    found: list[dict] = []
    for row in rows:
        mentions = memory_store.entity_mentions(conn, row["name"])
        for index, first in enumerate(mentions):
            for second in mentions[index + 1 :]:
                if len(found) >= limit:
                    return found
                try:
                    if judge_contradiction(cfg, first["snippet"], second["snippet"]):
                        found.append(
                            {
                                "entity": row["name"],
                                "a": {"path": first["path"], "snippet": first["snippet"]},
                                "b": {"path": second["path"], "snippet": second["snippet"]},
                            }
                        )
                except Exception as exc:  # noqa: BLE001 - a model failure must not crash
                    log.warning("contradiction check failed: %s", exc)
                    return found
    return found


def evaluate_contradictions(cfg: Settings, path: Path) -> dict:
    cases = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    true_positive = false_positive = false_negative = 0

    for case in cases:
        predicted = judge_contradiction(cfg, str(case["a"]), str(case["b"]))
        expected = bool(case["contradiction"])
        if predicted and expected:
            true_positive += 1
        elif predicted and not expected:
            false_positive += 1
        elif not predicted and expected:
            false_negative += 1

    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 1.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 1.0
    )
    return {"precision": precision, "recall": recall, "cases": len(cases)}
