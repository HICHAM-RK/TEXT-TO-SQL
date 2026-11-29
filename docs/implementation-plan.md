# Implementation Plan

## Delivery strategy

Build one thin trustworthy path through the full workflow before broadening features. CSV/DuckDB is the first vertical slice because it enables a reproducible local demo and tests the same contracts PostgreSQL will later implement.

Every stage ends in a demonstrable artifact, automated checks, and the relevant documentation update. A later stage may begin only when the earlier stage’s safety-relevant acceptance criteria pass.

## Skills by stage

Skills are agent working instructions, not application dependencies. Load only the skills listed for the current stage, read each selected `SKILL.md` fully, and apply them in the order shown. Add a conditional skill only when that kind of work is actually part of the task.

| Stage | Primary skills, in order | Conditional skills |
|---|---|---|
| 0 — Repository foundation | `mattpocock-skills:codebase-design` → `mattpocock-skills:writing-for-agents` → `git-workflow-and-versioning` → `ci-cd-and-automation` | `astryx` and `frontend-ui-engineering` for moving/evolving the prototype |
| 1 — Domain contracts | `mattpocock-skills:domain-modeling` → `api-and-interface-design` → `mattpocock-skills:tdd` | `documentation-and-adrs` only for a hard-to-reverse, non-obvious trade-off |
| 2 — CSV/DuckDB | `constraint-driven-development` → `mattpocock-skills:tdd` → `code-review-and-quality` | `debugging-and-error-recovery` when a test exposes unclear adapter/file behavior |
| 3 — Semantic layer and RAG | `context-engineering` → `mattpocock-skills:tdd` → `code-review-and-quality` | `mattpocock-skills:research` when choosing or changing retrieval methods |
| 4 — Strands and models | `context-engineering` → `mattpocock-skills:tdd` → `debugging-and-error-recovery` | `mattpocock-skills:research` for provider/framework decisions that current documentation cannot answer |
| 5 — Validation and approval | `constraint-driven-development` → `mattpocock-skills:tdd` → `code-review-and-quality` | `performance-optimization` for explain/cost-policy bottlenecks proven by measurements |
| 6 — API, SSE, audit | `api-and-interface-design` → `observability-and-instrumentation` → `mattpocock-skills:tdd` | `debugging-and-error-recovery` for retry, disconnect, or concurrency failures |
| 7 — Web integration | `astryx` → `frontend-ui-engineering` → `better-accessibility` → `browser-testing-with-devtools` | `better-interface`, `better-layout`, or `better-writing` for a specific diagnosed UI issue |
| 8 — PostgreSQL | `mattpocock-skills:tdd` → `debugging-and-error-recovery` → `code-review-and-quality` | `performance-optimization` only after query/connection profiling identifies a bottleneck |
| 9 — Hardening/release | `eval-plan` → `code-review-and-quality` → `ci-cd-and-automation` | `performance-optimization` for measured release-gate regressions; `mattpocock-skills:pr` when preparing a pull request |

At the start of any stage, use `planning-and-task-breakdown` if the stage is being split into implementation tasks. Before claiming the stage complete, use its listed verification/review skill and check the stage’s “Done when” criteria. Use `mattpocock-skills:writing-for-agents` whenever `AGENTS.md` is changed, and `mattpocock-skills:domain-modeling` whenever canonical domain language or invariants change.

## Stage 0 — Repository foundation

Work:

- Create the target monorepo directories and Python/TypeScript tooling.
- Move the accepted Astryx prototype from `prototype/` to `apps/web` while preserving behavior and its local agent instructions.
- Create `apps/api` package boundaries matching `docs/architecture.md`.
- Add Docker Compose for application PostgreSQL/pgvector and isolated test services.
- Configure CI for Python lint/type/test/eval smoke, frontend lint/build, and Astryx doctor.
- Keep `data/uploads`, local databases, credentials, and exports ignored; permit versioned demo fixtures.

Done when:

- A clean checkout can install and run API and web development servers from documented commands.
- Existing UI interactions still work in `apps/web`.
- CI runs all baseline checks and no secret or upload artifact is tracked.

## Stage 1 — Domain contracts and evaluation fixtures

Work:

- Implement typed domain entities, immutable value objects, states, and errors from `docs/domain-model.md`.
- Define `DataSource`, `ModelProvider`, `EmbeddingProvider`, `RetrievalStore`, `CredentialStore`, and `AuditStore` interfaces.
- Create representative CSV/PostgreSQL demo schemas and the first reviewed evaluation cases.
- Implement domain transition, approval-binding, and audit-event tests.

Done when:

- Invalid state transitions and mismatched approvals fail deterministically.
- Interfaces have no framework/provider types.
- At least one test covers every cross-cutting domain invariant.

## Stage 2 — CSV/DuckDB onboarding and execution

Work:

- Implement safe upload, deletion, CSV inspection, type inference, and workspace isolation.
- Implement `CsvDuckDBAdapter` and the shared DataSource contract tests.
- Build catalog and relationship-review API/UI.
- Implement bounded explain and read execution with safe CSV export.

Done when:

- A user uploads one or more CSVs, confirms a relationship, and runs a hand-authored approved read query.
- Unapproved joins, writes, oversized/malformed files, path escapes, timeouts, and formula-injection exports pass security tests.
- Deletion removes files and derived state and records an audit event.

## Stage 3 — Semantic layer and RAG

Work:

- Define strict YAML schemas for entities, metrics, dimensions, relationships, and glossary terms.
- Build draft generation plus human review/approval and versioning.
- Implement approved-record indexing with PostgreSQL full-text search and pgvector.
- Implement hybrid retrieval, workspace filtering, relationship expansion, and evidence citations.
- Add Titan behind `EmbeddingProvider` with a deterministic test implementation.

Done when:

- Only approved semantic versions and verified queries are retrievable.
- Raw rows, unreviewed corrections, and sensitive values are rejected from the index.
- Retrieval reaches the `≥90%` required-table recall gate on the current suite.

## Stage 4 — Strands workflow and model generation

Work:

- Implement the fixed typed workflow and user-safe stage events.
- Integrate Claude through Bedrock behind `ModelProvider`.
- Produce structured Intent, clarification, QueryPlan, SQLCandidate, and explanation outputs.
- Add deterministic provider fakes and recorded workflow replays.

Done when:

- No workflow path can reach execution before validation and approval.
- Ambiguous and impossible cases pause or abstain with recorded reasons.
- Hidden reasoning is absent from API events, logs, and audit records.

## Stage 5 — Deterministic validation and approval gateway

Work:

- Implement SQLGlot parsing, single-read-statement policy, object resolution, join checks, sensitive-field rules, and source capability rules.
- Integrate bounded DuckDB explain and resource policy.
- Fingerprint candidates and bind validation/approval to all relevant versions.
- Revalidate every user-edited candidate and invalidate stale approval.

Done when:

- The complete adversarial SQL suite is blocked before execution.
- Malicious write rejection is `100%` and unsafe executed statements are `0`.
- Schema, semantic, policy, or SQL drift invalidates approval.

## Stage 6 — API, SSE, audit, and results

Work:

- Implement FastAPI command endpoints and resumable SSE progress.
- Persist CSV source metadata and query sessions, and append audit events.
- Add execution gateway, result summaries, ephemeral paging, downloads, and feedback/review queue.
- Add allow-listed OpenTelemetry traces and structured logs.

Done when:

- A CSV question completes end-to-end through explicit “Run validated query” approval.
- Disconnect/retry behavior does not duplicate executions.
- Every attempted execution has a complete audit record and observability redaction tests pass.

## Stage 7 — Production web integration

Work:

- Replace prototype fixtures with API state while preserving its trust-first layout.
- Complete source onboarding, schema/sensitivity review, semantic review, clarification, SQL editing, validation, approval, results, history, and feedback flows.
- Add accessible loading, empty, error, blocked, and abstained states.

Done when:

- Browser tests complete the golden CSV journey and all security-critical UI states.
- The UI never enables execution from local-only state.
- Frontend lint/build and Astryx doctor pass with no failures.

## Stage 8 — PostgreSQL adapter

Work:

- Implement encrypted local credential storage and source disconnect.
- Implement PostgreSQL introspection, capabilities, explain, cancellation, timeout, and bounded read execution through SQLAlchemy.
- Run shared DataSource contract and security tests against isolated PostgreSQL.
- Add PostgreSQL onboarding and source-health UI.

Done when:

- PostgreSQL passes the same end-to-end workflow and release gates as CSV/DuckDB.
- Tests prove source credentials are read-only, schema-restricted, encrypted at rest, redacted, and removable.
- Adapter-specific behavior does not leak into domain/workflow modules.

## Stage 9 — Hardening and first release

Work:

- Expand the private suite beyond 50 reviewed cases across both source types.
- Run live Bedrock/Titan evaluations and fix failures by owning layer.
- Perform threat-model verification, dependency/secret scanning, backup/deletion checks, and local deployment documentation.
- Publish a versioned evaluation report and known-limitations document.

Done when:

- Every release gate in `docs/product-spec.md` and `docs/evaluation-plan.md` passes on a pinned commit and configuration.
- No unresolved critical/high security findings remain.
- A clean-machine rehearsal completes onboarding, question, clarification, approval, execution, export, feedback, history, and source deletion.

## Change policy after version one

Add Snowflake, BigQuery, Redshift, or Databricks one adapter at a time. Each proposal begins with capabilities and threat differences, implements the existing DataSource contract, adds dialect-specific cases, and passes the shared release gates before any product claim. French support begins with a separate reviewed semantic/evaluation corpus; it is not enabled through prompt translation alone.
