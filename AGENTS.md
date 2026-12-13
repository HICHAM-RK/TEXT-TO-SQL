# Agent Instructions

This repository builds a trust-first Text-to-SQL workbench. Optimize for semantic correctness, visible uncertainty, deterministic safety, and auditable execution—not for producing SQL at any cost.

Read `CONSTRAINTS.md` before writing code. Preserve its floor and thresholds; route any genuine exception through its Exceptions section with an owner and expiry.

## Read before changing code

- User-visible behavior or scope: read `docs/product-spec.md`.
- Domain terms, ownership, or workflow states: read `GLOSSARY.md` and `docs/domain-model.md`.
- Modules, interfaces, adapters, APIs, or orchestration: read `docs/architecture.md`.
- Database, file, model, credential, execution, or logging behavior: read `docs/security-model.md`.
- Prompts, retrieval, validation, models, or quality claims: read `docs/evaluation-plan.md`.
- Task sequencing and completion criteria: read `docs/implementation-plan.md`.
- Frontend work: also read `apps/web/AGENTS.md` for Astryx-specific rules.

## Non-negotiable invariants

- The runtime workflow remains: Understand → Retrieve → Plan → Validate → Explain → Await approval → Execute.
- Ambiguous or unsupported questions produce clarification or abstention, never guessed execution.
- Only validated, read-only SQL may be presented for approval.
- Any SQL edit invalidates prior validation and approval.
- Execution uses bounded resources and a separate read-only business-data credential.
- Raw result rows, secrets, and hidden model reasoning never enter prompts, embeddings, traces, or logs by default.
- RAG provides evidence; it never bypasses deterministic validation or user approval.
- New data sources implement the common `DataSource` contract and pass its contract tests.

## Working conventions

- Keep domain contracts independent of FastAPI, Strands, SQLAlchemy, DuckDB, and model-provider SDKs.
- Accept external dependencies at module boundaries and return typed results; avoid hidden global clients.
- Put provider-specific behavior behind the interfaces defined in `docs/architecture.md`.
- Treat semantic YAML, approved verified queries, and evaluation cases as reviewed source artifacts.
- Preserve unrelated user changes. Do not commit credentials, uploaded data, generated results, or local databases.
- When behavior changes, update the owning source-of-truth document and its tests in the same change.

## Definition of done

A task is complete only when its implementation-plan acceptance criteria are met, relevant tests pass, safety invariants remain covered, documentation is consistent, and no new lint/type/build failures are introduced. UI work must additionally pass the Astryx checks documented by the nearest frontend instructions.

## Local code navigation

For cross-module architecture or impact questions, start with a scoped lookup such as
`graphify def ReviewedQueryService`, `graphify callers NAME` or `graphify query "topic" --budget 800`.
Inspect the cited source to verify findings, especially runtime wiring and route prefixes.
For simple edits use the owning file directly. Keep the full graph and report out of session context.

After structural changes, refresh the local runtime-source index from the repository root with
`PYTHONHASHSEED=0 ~/.local/share/uv/tools/graphifyy/bin/python scripts/build_code_graph.py`
(or the Python interpreter belonging to your Graphify installation), then run `graphify export html`.
