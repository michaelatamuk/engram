"""Highlight anchoring and the search-side highlight chunks."""

from __future__ import annotations

from ....config import Settings
from ....core import simhash as core_simhash
from ....providers import embeddings
from ....store import vectors
from ....store.sqlite import catalog as catalog_store
from ....store.sqlite import highlights as highlight_store


def reanchor_highlights(conn, rel: str, body: str) -> None:
    """Move highlight offsets after an edit; never delete an orphan."""
    for row in highlight_store.highlights_for(conn, rel):
        quote = row["quote"]
        old = row["start_off"]
        positions: list[int] = []
        cursor = 0
        while True:
            found = body.find(quote, cursor)
            if found < 0:
                break
            positions.append(found)
            cursor = found + 1

        chosen: int | None = None
        if old is not None and old in positions:
            chosen = old
        elif len(positions) == 1:
            chosen = positions[0]
        elif old is not None:
            near = [p for p in positions if abs(p - old) <= 80]
            if len(near) == 1:
                chosen = near[0]

        if chosen is None:
            highlight_store.update_highlight_anchor(conn, int(row["id"]), None, None, True)
        else:
            highlight_store.update_highlight_anchor(
                conn, int(row["id"]), chosen, chosen + len(quote), False
            )


def index_highlight(
    conn,
    cfg: Settings,
    rel: str,
    highlight_id: int,
    quote: str,
    comment: str = "",
) -> None:
    """Highlights are ordinary chunks, so search and citations see them."""
    row = catalog_store.find_file(conn, rel)
    if row is None:
        return
    existing = catalog_store.chunk_for_highlight(conn, highlight_id)
    if existing is not None:
        catalog_store.delete_chunk(conn, int(existing["id"]))
    text = f"Highlight from {rel}: {quote.strip()}"
    if comment.strip():
        text += f"\n{comment.strip()}"
    vector = embeddings.embed([text], cfg)[0]
    chunk_id = catalog_store.add_chunk(
        conn,
        int(row["id"]),
        100_000 + highlight_id,
        "Highlight",
        text,
        core_simhash.to_signed(core_simhash.simhash(text)),
        None,
        None,
        highlight_id=highlight_id,
    )
    catalog_store.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))
