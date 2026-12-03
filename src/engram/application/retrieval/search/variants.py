"""Rule-based query variants, optionally rewritten by a model."""

from __future__ import annotations

from ....config import Settings
from ....config import aliases as alias_map
from ....core import query as core_query
from ....log import get
from ....providers import llm
from .budget import take_model_call

log = get("application.search")


def _search_variants(text: str, cfg: Settings) -> list[str]:
    """Rule-based by default; a model may propose variants when asked."""
    if cfg.rewrite == "off":
        return [text]

    mapping = alias_map.load(cfg.aliases)
    if cfg.rewrite == "llm" and take_model_call():
        try:
            answer = llm.chat(
                "Turn the question into up to three short search queries. "
                "One per line, no numbering, no commentary.",
                text,
                cfg,
                purpose="rewrite",
            )
            lines = [
                line.strip(" -•\t0123456789.")
                for line in answer.splitlines()
                if line.strip()
            ]
            lines = [line for line in lines if line][:3]
            if lines:
                return lines
        except Exception as exc:  # noqa: BLE001 - fall back to the rules
            log.warning("query rewriting failed (%s), using rules", exc)

    return core_query.variants(text, mapping)
