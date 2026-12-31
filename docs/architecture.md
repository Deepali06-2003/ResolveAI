# How a case becomes a review

[Project overview](../README.md) · [API](api.md) · [SQL schema](../backend/schema.sql)

![Service boundaries and data flow](architecture.svg)

The browser and API share a FastAPI origin. The browser holds the bearer token in memory. The server checks the signed token, the corresponding session and case ownership. The standalone Compose configuration starts an API container and a PostgreSQL container with pgvector. The optional Ollama integration is a separate local dependency.

## Evidence and search

1. An upload goes through request-size, file-type and ownership checks. A subprocess extracts PDF text or runs English OCR on images and textless pages. A per-case digest prevents exact duplicate uploads.
2. The indexer splits text into 160-token windows with 32-token overlap. MiniLM produces normalized 384-dimensional vectors. PostgreSQL stores passages with their evidence ID, page, model and position.
3. Dense retrieval sorts passages by cosine similarity. Hybrid ranking adds BM25, reciprocal rank fusion, query coverage and identifier matching. Similarity is a ranking signal. Structured answers still require a matching field.
4. The answer checker can show sources, surface competing values or abstain. It uses narrow templates for generated or typed claims. OCR errors and valid paraphrases can defeat these rules.

## Review lifecycle

![Planner choices from the example order](images/strategies.png)

The LangGraph workflow scopes evidence to pages with one recognized order. Read-only tools extract fields, audit contradictions, score document coverage and retrieve relevant text. The supervisor determines the order of audit and coverage checks. A deterministic planner compares strategies before the graph interrupts for a person to approve or return the plan.

An approval is bound to the latest run and its snapshot of review revision, confirmed fields and evidence IDs and digests. A database row lock serializes decisions. New evidence or a revision can make a paused or approved plan stale. An export recomputes the preview fingerprint and checks the current approval. Reviewers separately confirm each download. The application has no outbound filing step.

## Data model

![Database tables and checkpoint linkage](schema.svg)

| Storage | Purpose |
|---|---|
| accounts, sessions | Account identity, password hashes and revocable access |
| cases, reviews | Ownership and numbered snapshots of manual review inputs and findings |
| evidence, passages | Original files, extracted pages and model-specific vectors |
| field_snapshots | User-confirmed selections tied to evidence IDs |
| case_workflows | Run IDs and ownership, with a derived thread key for LangGraph checkpoints |
| evaluations | Per-request metrics and at most one current rating per run |
| setup_history | Tracks one-time checkpoint initialization |

The dashed link is an application-level thread key. LangGraph manages its own tables. Do not assume that deleting a case automatically erases checkpoint data. The legacy owner field is nullable. Unassigned cases require deliberate assignment before normal access.

## What changes at larger scale

Search currently ranks a case in memory, OCR blocks the upload until extraction finishes, and throttling is local to a process. Before handling real customer files, evaluate isolation for parsers, access controls and retention across files and checkpoints, a shared limiter, background extraction, TLS, storage limits and representative independent evaluation. The local demo does not implement those deployment controls.
