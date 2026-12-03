"""Generate the synthetic evaluation corpus.

Deterministic: no randomness, no timestamps, same output on every machine.
The corpus is committed, so this file documents how it was made and lets it
be regenerated when the schema of a question changes.

Run:  python eval/corpus/build.py
"""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent

# slug, title, area, owner, date, tags, subject, decision, tradeoff
NOTES = [
    ("storage-engine", "Choosing the storage engine", "platform", "Mira", "2026-01-12",
     "storage,decision", "the index needs a store that survives a crash without a separate service",
     "SQLite with write-ahead logging, one file per installation",
     "single-writer throughput caps around a few hundred writes per second"),
    ("search-fusion", "How results are fused", "search", "Jonas", "2026-01-19",
     "search,ranking", "vector and keyword results disagree about what matters",
     "reciprocal rank fusion with a constant of sixty",
     "rare exact terms can be outvoted by a crowd of semantic near-misses"),
    ("chunk-boundaries", "Where a passage ends", "search", "Mira", "2026-01-23",
     "chunking,quality", "fixed windows cut sentences in half and break code blocks",
     "split on headings first, then on measured character windows",
     "very short sections produce noisy fragments that need merging"),
    ("embedding-choice", "Which embedding model", "search", "Jonas", "2026-02-02",
     "embeddings,models", "the team needs one model for both Russian and English notes",
     "bge-m3 through an OpenAI-compatible endpoint, dimension 1024",
     "local inference needs several gigabytes of memory before the first query"),
    ("rerank-budget", "Reranking and latency", "search", "Priya", "2026-02-09",
     "rerank,latency", "the first answer must arrive before the user loses attention",
     "rerank only the top forty candidates and skip it when the pool is small",
     "cross-encoder scores are expensive and add a second model to operate"),
    ("index-reconcile", "Keeping the index honest", "platform", "Mira", "2026-02-14",
     "index,correctness", "deleted notes kept answering questions for weeks",
     "reconcile the index against the vault on every ingest run",
     "a vault mounted at the wrong path can delete the whole index"),
    ("gateway-auth", "Gateway authentication", "platform", "Tomas", "2026-02-20",
     "security,auth", "agents need to call the gateway without sharing a master key",
     "short-lived tokens signed per session, rotated every hour",
     "clock skew between machines invalidates tokens exactly at the boundary"),
    ("incident-outage", "Incident: the silent outage", "operations", "Priya", "2026-03-03",
     "incident,reliability", "a health check reported success while every request failed",
     "check a real query path instead of a static endpoint",
     "synthetic checks cost money and need their own credentials"),
    ("incident-queue", "Incident: the growing queue", "operations", "Tomas", "2026-03-11",
     "incident,queue", "a consumer stopped acknowledging messages and the backlog doubled nightly",
     "kill the consumer when the backlog age passes ten minutes",
     "restarts hide the bug and the backlog returns the next day"),
    ("backup-policy", "Backup policy", "operations", "Mira", "2026-03-18",
     "backup,operations", "backups were large, slow and never restored",
     "back up the vault and a manifest of hashes, rebuild the index on restore",
     "restores take minutes because everything is re-embedded"),
    ("oncall-rotation", "On-call rotation", "operations", "Priya", "2026-03-24",
     "oncall,process", "one engineer was paged every night for a month",
     "two-week rotation with a named secondary and a handover note",
     "knowledge transfer takes an hour every second Monday"),
    ("pricing-model", "How pricing works", "product", "Elena", "2026-04-01",
     "pricing,product", "per-seat pricing punished teams that shared a knowledge base",
     "charge for indexed passages rather than people",
     "passage counts are hard to explain to a buyer"),
    ("onboarding-flow", "First run experience", "product", "Elena", "2026-04-07",
     "onboarding,product", "new users saw an empty screen and left",
     "drop a file, paste a link or import a folder as the first three actions",
     "imports can take minutes and need progress that survives a reload"),
    ("telemetry-policy", "Telemetry policy", "product", "Tomas", "2026-04-15",
     "privacy,telemetry", "the product wanted usage data and the users wanted silence",
     "no telemetry by default, opt-in per installation, aggregate only",
     "without telemetry regressions are discovered by users instead of by us"),
    ("migration-notion", "Importing from Notion", "product", "Elena", "2026-04-22",
     "import,migration", "teams arrive with years of pages in a proprietary format",
     "accept a folder export and convert pages to markdown with front matter",
     "nested databases become flat notes and lose their relations"),
    ("search-filters", "Filters in the query string", "search", "Jonas", "2026-05-02",
     "search,filters", "users wanted to narrow results without a form",
     "parse path, tag and date filters from the query text before retrieval",
     "typing a colon in a normal sentence silently changes the meaning"),
    ("answer-citations", "Answers must cite", "search", "Mira", "2026-05-09",
     "answers,trust", "a confident answer without a source is worse than no answer",
     "every claim carries a bracketed source number and a refusal is allowed",
     "refusals frustrate users when the corpus is thin"),
    ("model-fallback", "When the model is down", "platform", "Tomas", "2026-05-16",
     "reliability,models", "the chat endpoint disappeared during a demo",
     "degrade to search-only results with a banner instead of an error page",
     "users mistake search results for an answer and stop reading"),
    ("graph-scope", "Graph view scope", "product", "Elena", "2026-05-21",
     "graph,ui", "every knowledge tool ships a graph and most users never open it",
     "ship a capped neighbourhood view instead of a full force graph",
     "the capped view hides the shape that made graphs interesting"),
    ("sync-strategy", "Syncing two machines", "platform", "Mira", "2026-05-29",
     "sync,storage", "the same note was edited on a laptop and a desktop on the same day",
     "git for files and content hashes as write preconditions",
     "conflicts are rare but require a manual decision when they happen"),
    ("retention-rules", "Retention and deletion", "operations", "Priya", "2026-06-04",
     "retention,privacy", "deleting a note left its text inside the search index",
     "delete from every derived table in the same transaction as the file",
     "deletion is slower because it touches four tables"),
    ("cost-guard", "Guarding model spend", "operations", "Tomas", "2026-06-11",
     "cost,models", "a looping agent burned a month of budget in an afternoon",
     "cap model calls per query and per day, refuse politely at the cap",
     "a legitimate deep question can hit the cap and feel broken"),
    ("accessibility", "Accessibility baseline", "product", "Elena", "2026-06-18",
     "accessibility,ui", "keyboard users could not reach the result list",
     "every action reachable by keyboard, visible focus, announced errors",
     "keyboard shortcuts conflict with screen reader commands"),
    ("localization", "Language of the interface", "product", "Elena", "2026-06-25",
     "language,ui", "notes are bilingual while the interface is English only",
     "interface stays English, answers follow the language of the question",
     "mixed-language notes retrieve inconsistently across models"),
    ("pdf-pipeline", "Reading PDFs", "search", "Jonas", "2026-07-02",
     "pdf,parsing", "half the archive is scanned and has no text layer",
     "extract the text layer when present, flag scans for a later OCR pass",
     "scans without a text layer are invisible until OCR exists"),
    ("entity-linking", "Linking people and projects", "search", "Mira", "2026-07-09",
     "entities,links", "the same project appears under three spellings",
     "an alias map plus extracted mentions, both reviewed by a human",
     "automatic merges are wrong often enough to lose trust"),
    ("digest-design", "The daily digest", "product", "Elena", "2026-07-16",
     "digest,product", "a summary nobody reads is worse than no summary",
     "five items maximum, each with a reason and a link",
     "choosing the five is hard and subjective"),
    ("test-strategy", "Testing strategy", "engineering", "Priya", "2026-07-23",
     "testing,quality", "unit tests passed while the product was broken end to end",
     "unit tests for logic, integration tests for wiring, a recorded manual pass for the UI",
     "the manual pass does not run on every commit"),
    ("release-process", "Release process", "engineering", "Tomas", "2026-07-30",
     "release,process", "releases were cut by hand and the changelog was a guess",
     "tag, generate the changelog from commits, build once and promote the same artifact",
     "promotion requires an environment that can hold the artifact"),
    ("doc-style", "Writing internal docs", "engineering", "Mira", "2026-08-06",
     "docs,process", "documents described what was built and never why",
     "every design doc answers why, what we rejected and what would make us revisit",
     "writing the why takes longer than writing the what"),
]

TEMPLATE = """# {title}

Owner: {owner} · Decided: {date} · Area: {area} · Tags: {tags}

## Context

We are working on {subject}. The team has been carrying this question for a
while and it keeps resurfacing in reviews, so it needs a written answer rather
than another meeting. {area_cap} owns the outcome and is expected to defend it
in the next planning round.

## Decision

{decision}.

## Why

The reasoning is mostly about cost of ownership. Anything we add has to be
operated by the same small group of people, so a solution that needs a new
service, a new credential or a new dashboard is a hard sell even when it is
technically better. The chosen option keeps the failure modes visible and the
recovery path short.

## Trade-offs

We accept that {tradeoff}. This is a deliberate trade, not an oversight. If it
starts costing more than the alternative would have, the decision should be
revisited with numbers rather than opinions.

## What we rejected

- Buying a hosted service for this, because it moves the data off the machine
  and adds a vendor to the critical path.
- Doing nothing, because the problem had already produced two visible
  incidents and one support thread.

## How we will know it worked

We will look at the same signals in six weeks. If the symptom that triggered
this decision is gone and nobody has asked for the rejected alternative, the
choice stands. If the symptom moved somewhere else, the trade-off was wrong
and this note should be updated rather than quietly abandoned.
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    written = 0
    for slug, title, area, owner, date, tags, subject, decision, tradeoff in NOTES:
        body = TEMPLATE.format(
            title=title,
            owner=owner,
            date=date,
            area=area,
            tags=tags,
            subject=subject,
            decision=decision[0].upper() + decision[1:],
            tradeoff=tradeoff,
            area_cap=area[0].upper() + area[1:],
        )
        (OUT / f"{slug}.md").write_text(body, encoding="utf-8")
        written += 1
    print(f"wrote {written} notes to {OUT}")


if __name__ == "__main__":
    main()
