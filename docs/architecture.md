# Architecture

## Architectural intent

The system separates domain decisions from frameworks and providers. Deep modules expose small typed interfaces; PostgreSQL, CSV/DuckDB, Bedrock, Titan, pgvector, and Strands remain replaceable implementations at explicit seams.

## System flow

```text
React/Astryx web app
        │ REST commands + SSE events
        ▼
FastAPI application layer
        │
        ▼
Query workflow (Strands fixed state machine)
  Understand → Retrieve → Plan → Validate → Explain → Await approval → Execute
       │           │         │         │                         │
       │           │         │         └── SQL policy + EXPLAIN  │
       │           │         └── ModelProvider                   │
       │           └── RetrievalStore + EmbeddingProvider        │
       └── ModelProvider                                         │
                                                               ▼
                                               DataSource interface
                                               ├── CSV/DuckDB
                                               └── PostgreSQL
```

Strands orchestrates allowed transitions and tool calls. It does not replace the semantic layer, retrieval, validation, approval, or execution gateway.

## Target monorepo

```text
AGENTS.md
GLOSSARY.md
apps/
├── api/
│   ├── src/
│   └── tests/
└── web/
semantic/
├── metrics/
├── entities/
├── relationships/
└── glossary/
evals/
├── cases/
└── fixtures/
data/
├── demo/
└── uploads/          # local, ignored
docs/
├── product-spec.md
├── domain-model.md
├── architecture.md
├── evaluation-plan.md
├── security-model.md
└── implementation-plan.md
```

`apps/web` contains the accepted UI starting point. Evolve it in place; do not rebuild the interaction from scratch.

## Modules and interfaces

### Domain (`apps/api/src/domain`)

Owns the types and invariants in `domain-model.md`. It depends on no web, agent, database, or model SDK. Domain operations accept values and return typed outcomes.

### Application (`apps/api/src/application`)

Coordinates onboarding, query sessions, approval, execution, feedback, and review queues. It owns use cases and ports but not provider implementations.

### Workflow (`apps/api/src/workflow`)

Implements the fixed state machine and Strands integration. Each stage accepts a typed state and emits a typed result plus user-safe progress events. A stage cannot call execution unless the domain state permits it.

### Semantic catalog (`apps/api/src/semantic` and `semantic/`)

Loads, validates, versions, and resolves semantic YAML. It rejects unknown fields, duplicate canonical names, invalid formulas, and relationships that do not map to the active catalog.

### Retrieval (`apps/api/src/retrieval`)

Indexes and searches catalog metadata, semantic definitions, documentation, and verified queries. It combines PostgreSQL full-text and pgvector rankings, then expands approved relationships. It returns an EvidenceBundle with citations; it never returns raw source rows by default.

### SQL planning and validation (`apps/api/src/text_to_sql_api/workflow` and `adapters`)

Builds a displayable QueryPlan and SQLCandidate, then validates with SQLGlot plus source capabilities and deterministic policies. Validation is fail-closed for parser ambiguity, unknown objects, multiple statements, writes, disallowed functions, unapproved joins, or unavailable resource planning.

### Execution gateway (`apps/api/src/execution`)

Verifies approval binding, applies limits, delegates to a DataSource, normalizes result metadata, and writes audit events. It is the only module allowed to execute business SQL.

### API (`apps/api/src/api`)

FastAPI exposes command endpoints and SSE progress. It maps transport data to application contracts; route handlers contain no workflow or SQL policy logic.

### Web (`apps/web`)

React/TypeScript with Astryx. It renders onboarding, workflow progress, evidence, plan, SQL review, validation, approval, results, history, and feedback. Server state is authoritative; the UI cannot manufacture a passed validation or approval.

## Core seams

### `DataSource`

```python
class DataSource(Protocol):
    def capabilities(self) -> SourceCapabilities: ...
    async def introspect(self) -> CatalogSnapshot: ...
    async def explain(self, query: ValidatedQuery) -> ExplainResult: ...
    async def execute(self, query: ApprovedQuery, limits: QueryLimits) -> QueryResult: ...
    async def healthcheck(self) -> HealthStatus: ...
    async def close(self) -> None: ...
```

Initial implementations:

- `CsvDuckDBAdapter`: local files, DuckDB dialect/capabilities, no network credential.
- `PostgreSQLAdapter`: SQLAlchemy-managed connections using a source-specific read-only role.

Future warehouse adapters implement the same behavioral contract and contract-test suite. Capabilities express dialect features instead of branching on adapter names.

### `ModelProvider`

Accepts a structured task, bounded evidence, output schema, and privacy policy; returns a typed response plus usage metadata. The initial implementation uses Claude through Amazon Bedrock. Domain and workflow code do not import Bedrock types.

### `EmbeddingProvider`

Embeds approved index records and queries. The initial implementation uses Amazon Titan. Records are classified before embedding, and the interface supports re-indexing by provider/model version.

### `RetrievalStore`

Upserts versioned index records, performs hybrid lexical/vector search with workspace filtering, and deletes records by workspace plus owning artifact/version. The initial implementation uses PostgreSQL full-text search and pgvector.

### `CredentialStore`

Stores encrypted source credentials by opaque reference, retrieves them only for an authorized adapter operation, and deletes them on disconnect. The initial local implementation uses an application master key outside the repository.

### `AuditStore`

Appends domain audit events and reads reconstructed query-session history. It receives redacted typed events, not arbitrary log payloads.

Development and tests may use process-local stores when no application database DSN is configured.
Production fails at startup without `TEXT_TO_SQL_APP_DATABASE_DSN`; it never silently accepts
volatile storage. With that DSN, the API composes the restricted PostgreSQL application-metadata
stores and manages their shared connection pool for the process lifespan.

Stage 6 stores application metadata under the restricted `app_metadata` schema. Execution claims
retain only a SHA-256 digest of the client idempotency key, the request fingerprint, sanitized state,
and timestamps. Audit events are append-only and workspace-scoped; each event records an allow-listed
actor category plus the source and catalog/semantic/policy versions relevant to the candidate. Raw
rows, credentials, and arbitrary payloads are absent from these schemas. Query Session snapshots use
an explicit versioned JSON codec, optimistic version checks, and workspace-scoped reads. They retain
the question, evidence references, plan, SQL candidate, validation, approval, and workflow state, but
never complete result rows. A second API process can reconstruct this authoritative state after a
restart; ephemeral rows remain available only in the process that executed the query.

CSV source snapshots are also versioned in PostgreSQL. Their allow-listed JSON contains source,
catalog, relationship, upload identifier, size, and digest metadata, but never uploaded rows or an
absolute file path. At process startup the API reconstructs every path through the workspace-scoped
file store, verifies the stored size and SHA-256 digest, re-introspects the structural catalog, and
only then rebuilds the DuckDB adapter. Startup fails closed when an owned file or catalog no longer
matches, so an awaiting-approval session cannot execute against silently changed CSV content.

## API shape

Representative commands:

- `POST /workspaces/{id}/sources/postgres`
- `POST /workspaces/{id}/sources/csv`
- `POST /workspaces/{id}/sources/{source_id}/csv-files`
- `POST /sources/{id}/catalog/review`
- `GET /sources/{id}/catalog?workspace_id={workspace_id}`
- `POST /sources/{id}/catalog/preview`
- `POST /sources/{id}/deletion`
- `POST /semantic-definitions/{id}/approve`
- `POST /query-sessions`
- `POST /query-sessions/{id}/clarifications`
- `POST /query-sessions/{id}/sql-candidates`
- `POST /query-sessions/{id}/approvals`
- `POST /query-sessions/{id}/executions`
- `GET /query-sessions/{id}`
- `GET /query-sessions/{id}/results`
- `GET /query-sessions/{id}/export.csv`
- `POST /query-sessions/{id}/feedback`
- `GET /workspaces/{id}/review-candidates`
- `GET /query-sessions/{id}/events` (SSE)

Session creation, SQL revision, approval, execution, and feedback require an `Idempotency-Key`
header. Start, revision, and approval use a shared workspace-scoped command-claim store bound to the
command kind and request fingerprint; identical completed retries read the authoritative session,
different payload reuse conflicts, and an in-flight outcome is not applied again. Execution uses its
stricter claim bound to the session, candidate revision, and candidate fingerprint before approval
consumption or source access. The PostgreSQL claim adapters acquire keys atomically across API
processes; process-local implementations remain development fallbacks.
Startup reconciliation compares unfinished start, revision, and approval claims with the
authoritative Query Session. It completes a claim only when the exact request fingerprint is proven
applied; otherwise it finalizes the claim as non-retryable `unknown` rather than applying it again.
Before source access, the claim receives a durable execution identifier. On startup, reconciliation
repairs a known succeeded or failed claim from its authoritative session and audit state; otherwise
it appends an idempotent `execution_outcome_unknown` audit event, emits a safe progress state, and
finalizes the claim as permanently non-retryable `unknown`.

SSE events use monotonic numeric IDs and contain only stage, status, display message, artifact
references, and timestamp—never hidden reasoning or private rows. `Last-Event-ID` resumes strictly
after the acknowledged event within the same workspace and Query Session. The endpoint emits comment
heartbeats while following live progress; a finite replay mode is available for deterministic clients
and tests. Disconnect checks occur before each pending event, so a client can resume after the last
event it actually received. Disconnecting an execution request cancels the source operation; the CSV
adapter interrupts DuckDB and waits for its worker to stop.

During Stage 2, a CSV source remains in `reviewing` while files are added. Each
addition creates a new immutable catalog version and may return structural
relationship proposals. The catalog-review command activates only the exact
proposal identifiers the user selected; field-name similarity never activates
a relationship by itself.

Schema Explorer reads the workspace-owned active catalog under the source mutation lock.
It introspects DuckDB, compares the structure with the reviewed version, and returns the
approved snapshot. Unknown or foreign sources return 404. Inactive or unverifiable catalogs
return 409. Refresh preserves the original review decision.

A preview request supplies a workspace and relation with an idempotency key. The handler
prepares the fixed reviewed question `Preview up to 3 rows from {relation}` in a separate
Query Session. The inspector uses the standard approval, execution and paged results routes.
The analysis composer retains its own session while the user inspects samples.

Complete bounded result rows live only in the process-scoped `ResultStore`. The results endpoint
returns workspace-scoped windows capped at 200 rows, and CSV export reads the same ephemeral result.
The authoritative Query Session persists only a result schema/summary: columns, returned row count,
truncation status, and a display-safe sentence. After a process restart, session history still shows
that summary while page and export requests explicitly report that complete rows are unavailable.

Feedback submission requires a workspace-scoped idempotency key whose raw value is never stored.
Ratings are accepted only for completed, blocked, failed, or abstained Query Sessions. A proposed
meaning or SQL correction creates a durable `pending` Review Candidate; the queue has no path into
retrieval, prompt assembly, execution, or evaluation until a later explicit human-review promotion
use case is implemented. The repository also retains the candidate binding and an `audit_recorded`
marker. Feedback audit event IDs are deterministic, so a same-key retry repairs an interruption
between feedback persistence and audit completion without duplicating events or changing the bound
artifact versions.

## Persistence roles

Version one may use one PostgreSQL service with distinct roles and schemas:

- **Business-source role:** external source-specific, read-only, restricted to approved schemas.
- **Application role:** writes workspaces, catalogs, sessions, audit records, and review state.
- **Retrieval role:** writes/reads full-text and pgvector indexes; cannot execute against business sources.

CSV files and DuckDB working state live under the workspace data directory. Uploads are deleted only through the explicit workspace-scoped source-deletion use case. Stage 2 result exports are generated from bounded completed results, neutralize spreadsheet-formula markers, and are returned without being persisted.

## Observability

The HTTP boundary emits one allow-listed structured event and OpenTelemetry span per request. Its
complete field set is request ID, HTTP method, route template, status code, sanitized outcome, and
duration. Those same fields drive request count, server-error count, and duration histogram RED
instruments. Route templates avoid path-value cardinality, and request IDs are accepted only through
a restricted 64-character format or generated by the server. The runtime may install its standard
OpenTelemetry provider/exporter; instrumentation never accepts arbitrary attributes. SQL text may
appear in the protected product audit record under its retention policy, but not in general logs,
metrics, or spans.

## Dependency rules

1. Domain imports nothing from outer layers.
2. Application and workflow depend on interfaces, never concrete providers.
3. Adapters depend inward on contracts and translate provider types at their boundary.
4. API and UI cannot bypass application use cases.
5. Execution is reachable only through the execution gateway.
6. Tests use the same public interfaces as production; adapter contract tests run against isolated fixtures.

### SQL Studio

The web client fetches the approved catalog before opening the editor. It binds drafts
to that source in memory. An analysis import carries the SQL, question and original
session identifier into a new tab. Validation posts the draft and catalog version to
`POST /sources/{source_id}/studio/validate`. The server resolves the plan from its
own catalog and submits it to the reviewed-query service. Approval, execution,
progress, result pages and CSV export use the same commands as AI Analysis.

The assistant endpoint returns an explanation and optional replacement SQL. The default
provider uses reviewed examples and bounded edits. Selecting Bedrock explicitly routes
the request through the Strands adapter when a model is configured. Applying a suggestion
changes the draft and clears its validation. Chart exports use the bounded rows currently
shown in the Studio results view.

### Query History

The in-memory and PostgreSQL reviewed-session repositories project a workspace’s visible
sessions without result cells. Both AI Analysis and SQL Studio appear in the same list.
The API returns filtered summaries with a timestamp and session-ID cursor; it reads
execution timing from progress events for the returned page. SQL search text travels
in the POST body. PostgreSQL uses the existing query_sessions table with an additive
history_hidden flag. Existing installations pick up the column by rerunning the
idempotent application migration. The process-local adapter loses records on restart.

Details reuse the session and result-page endpoints. Chart previews and result
observations are reconstructed from available bounded rows. The application does not
persist chart selections, unrestricted result sets or an assistant conversation
transcript. Reopening historical SQL verifies the stored upload digest and original
catalog, then starts Studio with that exact source. Rerunning submits the historical
SQL as a new manual draft for validation and one-time approval.

## Saved insight persistence

The insights routes use the reviewed-query service for source verification, execution, rows and CSV export. The insight repository stores workspace-scoped records in application metadata. Memory and PostgreSQL implement the same version-checked write contract. Reapply the idempotent application migration to existing PostgreSQL installations before serving these routes. The library search request carries its text in the body.

### Workspace configuration projection

GET /api/v1/settings reads the same process configuration used by execution, SQL Studio, CSV ingestion and application storage. Its response is an explicit allowlist of limits and capability flags. The browser stores only the preferred library layout.

### CSV column and relationship profiles

DuckDB computes column counts and distinct key overlap inside its restricted source connection. Only aggregate counts leave the adapter. Relationship comparison groups each side before joining the two sets of keys and examines at most 50,000 source records per side. The source service excludes sensitive fields, requires matching types, skips pairs without shared keys or without a unique side in the observed records, and bounds automatic comparisons per revision. Manual mappings retain their origin and observed counts. Only mappings explicitly selected in the catalog review can ground a query plan.

### Configurable AI providers

```mermaid
flowchart LR
  Settings[AI Providers settings] --> Registry[Local provider registry]
  Analysis[CSV Analysis] --> Port[ModelProvider]
  Studio[SQL Studio] --> Port
  Port --> Registry --> HTTP[HTTPX provider transport]
  HTTP --> Provider[Selected model API]
  Provider --> Typed[Typed response validation]
  Typed --> SQL[Catalog grounding and SQL validation]
  SQL --> Approval[User approval]
  Approval --> Execution[Bounded DuckDB execution]
```

OpenAI, Groq, OpenRouter, Mistral and DeepSeek use their chat-compatible endpoints. Anthropic, Gemini and Ollama use native message payloads. Gemini calls `generateContent` with JSON response mode and validates the result locally. The adapter tracks normalized usage when reported by the provider. The backend treats catalog entries as untrusted evidence. Model suggestions remain separate from execution and use the same deterministic query validator.

Anthropic discovery follows the Models API's `last_id` cursor while additional pages are available. Discovery for Anthropic and Gemini shares one deadline and rejects repeated or malformed cursors, so a failed listing cannot be presented as complete.

Gemini discovery uses the native Models API to list models that advertise `generateContent`. It reads cursor pages within the configured request deadline and sends the key in a header. Discovery cannot establish that a specific model will satisfy the structured output contract. Users can run the connection test to verify that capability before sending application data.

OpenRouter discovery uses its public catalog filtered for text output and response-format support. It sends no API key. Configuration requires a concrete model ID, excludes router aliases and presets, and disables provider fallback on inference calls.

The connection test reports input and output tokens when the provider supplies usage. The test does not activate or save a profile. Its result is cleared when the credential, endpoint or model changes.

For local startup, set `TEXT_TO_SQL_AI_PROVIDER` and `TEXT_TO_SQL_AI_MODEL`. Supply `TEXT_TO_SQL_AI_API_KEY` through the process environment for cloud providers. Ollama uses `TEXT_TO_SQL_AI_OLLAMA_ENDPOINT` with a default of `http://127.0.0.1:11434`. Use a chat model that can return a typed response. Provider discovery may list models without this capability. Use the connection test for the exact configured model.

To accept a potentially billable smoke test, run `uv run --project apps/api python scripts/check_ai_provider.py --accept-provider-cost` from the repository root with the selected provider configured. It sends a synthetic boolean probe without application data. Independently run a single-CSV and confirmed multi-table analysis in the UI for each live model used for release. No live calls are part of the automated regression suite.

For the live CSV acceptance workflow, use `uv run --project apps/api python scripts/check_ai_workflow.py --accept-provider-cost`. It loads synthetic fixtures into a temporary workspace, verifies exact one-file and four-file totals after approval, and checks structured interpretation and SQL Studio explanation. It validates the Studio correction and verifies its exact totals after a separate approval. Select `--case single` or `--case related` to run a narrower check. The script can send up to five provider requests. It uses no existing uploads or metadata database.

To use the default profile already saved in the running local API on port 8000, add `--local-profile PROVIDER MODEL` with the exact provider ID and model ID. This mode checks the default profile before running, creates a dedicated workspace for the synthetic fixtures, and removes those sources afterward. Keep the default profile selected for the run. The reported token changes use the server's shared profile counters.
