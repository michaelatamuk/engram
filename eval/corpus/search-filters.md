# Filters in the query string

Owner: Jonas · Decided: 2026-05-02 · Area: search · Tags: search,filters

## Context

We are working on users wanted to narrow results without a form. The team has been carrying this question for a
while and it keeps resurfacing in reviews, so it needs a written answer rather
than another meeting. Search owns the outcome and is expected to defend it
in the next planning round.

## Decision

Parse path, tag and date filters from the query text before retrieval.

## Why

The reasoning is mostly about cost of ownership. Anything we add has to be
operated by the same small group of people, so a solution that needs a new
service, a new credential or a new dashboard is a hard sell even when it is
technically better. The chosen option keeps the failure modes visible and the
recovery path short.

## Trade-offs

We accept that typing a colon in a normal sentence silently changes the meaning. This is a deliberate trade, not an oversight. If it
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
