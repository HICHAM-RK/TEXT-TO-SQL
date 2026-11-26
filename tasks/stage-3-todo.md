# Stage 3 Semantic Layer and RAG Tasks

## Slice 1 — Strict semantic package

- [x] Define strict entity, dimension, metric, relationship, glossary, and manifest schemas.
- [x] Load a versioned semantic package from YAML.
- [x] Reject unknown fields and duplicate canonical names across asset kinds.
- [x] Validate every relation, field, and relationship against the bound Data Catalog.
- [x] Represent metric formulas structurally and reject invalid aggregation/field combinations.
- [x] Add an approved demo semantic package for the CSV fixture.
- [x] Pass focused semantic tests, typing, lint, and the repository gate.

## Slice 2 — Review and indexing policy

- [x] Implement draft creation, immutable approval, and version lookup.
- [x] Project only approved/classified assets to `IndexRecord` values.
- [x] Reject raw rows, sensitive values, credentials, and unreviewed corrections.
- [x] Cover approval and content-policy mutations with tests.

## Slice 3 — Deterministic retrieval

- [x] Add deterministic `EmbeddingProvider` test implementation.
- [x] Add in-memory hybrid lexical/vector retrieval store.
- [x] Enforce workspace and evidence-kind filters.
- [x] Expand only approved semantic/catalog relationships.
- [x] Return versioned Evidence Bundle citations and retrieval reasons.

## Slice 4 — PostgreSQL full-text and pgvector

- [x] Add application/retrieval schema migrations and retrieval-role grants.
- [x] Implement upsert, hybrid search, and owner-version deletion.
- [x] Run isolation and contract tests against isolated PostgreSQL.

## Slice 5 — Titan and evaluation

- [x] Implement Titan embeddings behind `EmbeddingProvider`.
- [x] Add provider-version re-indexing behavior and deterministic fakes.
- [x] Add reviewed retrieval evaluation cases.
- [x] Produce a reproducible recall report and meet the `>=90%` gate.

## Stage checkpoint

- [x] All Stage 3 “Done when” criteria in `docs/implementation-plan.md` are proven.
- [x] Five-axis review has no unresolved required findings.
- [x] `make check` and CI pass.
