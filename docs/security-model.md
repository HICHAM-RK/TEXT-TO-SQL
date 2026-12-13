# Security Model

## Security objective

The product may inspect sensitive metadata and execute analytical reads. Its security boundary must assume that user questions, uploaded files, database metadata, documentation, retrieved text, and model output can all be malformed or adversarial. No model decision grants database authority.

This model reduces risk; it is not a privacy, compliance, or correctness certification.

## Protected assets

- PostgreSQL credentials and the local application master key.
- Uploaded CSV contents and generated exports.
- Business schemas, metadata, sensitive classifications, and semantic definitions.
- User questions, SQL candidates, results, feedback, and audit history.
- Application metadata and retrieval indexes.

## Trust boundaries

1. Browser ↔ API: untrusted input and output rendering.
2. API ↔ model/embedding providers: controlled disclosure to an external processing boundary.
3. API ↔ business source: privileged read path with source-specific credentials.
4. API ↔ uploaded files/DuckDB: untrusted local file parsing and query execution.
5. Application metadata ↔ retrieval index: only approved, classified records may cross.

## Credential handling

- Use separate credentials for application metadata, retrieval storage, and every business source.
- PostgreSQL business credentials must be read-only and restricted to approved schemas/views.
- Encrypt stored source credentials with a local application master key that is never committed or logged.
- Persist only opaque credential references in domain records.
- Decrypt only at adapter call time and keep plaintext lifetime minimal.
- Deleting/disconnecting a source removes its stored credential and terminates pooled connections.
- Redact credentials and connection strings from exceptions, traces, model inputs, and audit events.

## File handling

- Accept CSV only in version one; validate extension, MIME where available, size, encoding, and parseability.
- Use generated identifiers and a workspace-scoped directory; never trust the submitted filename as a path.
- Reject traversal, symlink escape, archive payloads, and unsupported compression.
- Enforce the configured per-file limit (100 MB default) before and during streaming.
- Parse and query in a resource-bounded process/context; cap memory, temporary storage, rows, and execution time.
- Treat cell content and headers as untrusted data, not instructions.
- Delete uploaded files and derived DuckDB state only through explicit source deletion, and record the deletion.

## Model and RAG privacy

Allowed retrieval/index content: catalog structures, approved semantic YAML, reviewed documentation, verified queries, aggregate summaries, and explicitly approved samples.

Disallowed by default: credentials, complete raw rows, complete query results, hidden reasoning, unreviewed corrections, and sensitive values.

Metadata and documents may contain prompt injection. The workflow labels retrieved content as evidence, uses structured provider inputs, limits tool access, and treats instructions found inside evidence as data. Provider output remains untrusted until deterministic validation passes.

## SQL safety pipeline

Every new or edited SQL candidate passes all steps:

1. Parse exactly one statement with the declared dialect using SQLGlot.
2. Permit only an analytical query root; reject DDL, DML, transaction, session, copy/export, extension, and administrative statements.
3. Reject comments or constructs that prevent complete classification.
4. Resolve every relation and column against the bound catalog version.
5. Verify joins against approved relationships and reject accidental Cartesian products.
6. Apply source/function allow-lists and deny dangerous or side-effecting functions.
7. Apply sensitive-field and row/column policy checks.
8. Add/enforce result, timeout, and source resource limits.
9. Request a non-executing plan (`EXPLAIN` or source equivalent) and reject policy/cost violations.
10. Produce a Validation Report bound to the candidate fingerprint and all relevant versions.

String matching alone is never the safety boundary. Database permissions remain the final defense if parsing or policy logic fails.

## Approval and execution

- “Run validated query” is disabled unless the current candidate has a passed report.
- Approval is explicit and bound to exact SQL/source/catalog/semantic/policy versions.
- Any edit or version drift invalidates approval and repeats the entire safety pipeline.
- The execution gateway rechecks the binding immediately before running.
- One approval permits one bounded attempt. A transport retry with the same idempotency key only
  replays the known outcome; a new execution command requires another approval.
- The source session is read-only and applies statement timeout and result limits independently of SQL text.
- Cancellation is attempted when the client disconnects or the timeout expires.

### CSV table samples

Catalog reads expose structural metadata. The separate preview command matches a single exact
catalog relation, quotes identifiers, excludes fields marked sensitive, projects at most four
columns and limits the query to three rows. CSV ingestion currently initializes an empty
sensitivity set. The user reviews the displayed projection before granting one execution.
The server rejects SQL revisions for these fixed previews. The normal validation, workspace,
execution, audit and process-scoped result controls apply. Rows stay out of model context,
retrieval, application logs and durable session snapshots.

## Output and browser safety

- Render questions, metadata, SQL, errors, and result cells as text; never as executable HTML.
- Protect command endpoints against cross-site request forgery according to deployment mode.
- Set restrictive content-security, framing, and MIME-sniffing headers.
- CSV downloads must mitigate spreadsheet-formula injection for cells beginning with formula markers.
- Result pages are workspace-scoped and capped at 200 rows per response. Complete rows remain only in
  process memory and are removed when a new SQL Candidate revision invalidates the prior result.
- Error messages shown to users are useful but exclude credentials, internal paths, and provider payloads.

## Audit and observability

Audit every candidate, validation, approval, blocked execution, attempted execution, and deletion. Audit records are append-only at the application boundary and carry actor, timestamp, workspace, source, artifact versions, and sanitized outcome.

Idempotency keys are hashed before entering persistence. PostgreSQL claim acquisition uses a
transaction-scoped lock over the workspace and key digest, so concurrent processes cannot consume the
same approval twice. An explicit unknown/in-flight outcome remains non-retryable until reconciled.
Session creation, SQL revision, and approval also claim a workspace-scoped key before mutation. The
claim binds the command kind, safe request fingerprint, and resulting Query Session identifier;
completed retries read server-authoritative state, while payload reuse or an unfinished prior
outcome conflicts instead of duplicating state.
The execution identifier is bound to the claim before attempt-side effects. Startup reconciliation
uses the authoritative Query Session and audit stream to finish known outcomes; an interrupted or
contradictory attempt receives a deterministic privacy-shaped unknown-outcome audit event and a
durable `unknown` claim. Reconciliation never reruns business SQL.

Progress events are an allow-listed projection rather than workflow traces. They contain a stage,
status, safe display message, optional artifact identifier, and timestamp. SSE replay always applies
both workspace and Query Session filters, and `Last-Event-ID` is parsed as a non-negative integer.

Durable Query Session snapshots use an explicit allow-listed schema and optimistic version checks.
The serializer has no result-row field, validates candidate fingerprints and artifact bindings while
loading, and always reconstructs `result=None`. Reads and writes include the workspace identifier;
stale writers receive a conflict instead of overwriting a newer approval or execution transition.
The durable result summary contains schema and counts but no cell values; pagination and CSV export
are unavailable after the process holding the ephemeral result terminates.

Durable CSV source metadata stores upload identifiers, original names, sizes, SHA-256 digests, and
the reviewed structural catalog, but not uploaded rows or absolute file paths. On restart, paths are
reconstructed through the workspace-scoped file store, each owned file is checked for symlink,
size, and digest drift, and the adapter re-introspects its schema before the source becomes
available. Missing or changed files fail startup rather than invalidating an approved binding
silently.

Feedback idempotency keys are SHA-256 hashed before persistence. Proposed meaning and SQL corrections
are untrusted review data: they are stored in the protected application schema, excluded from audit
payloads and general telemetry, and always enter with `pending` status. Submission never validates,
executes, indexes, embeds, or retrieves corrected SQL. Only a separate future human-review command may
promote an approved correction to a Verified Query or evaluation case.

Feedback persistence and its audit stream are restart-repairable. The protected feedback record
retains the candidate binding plus an audit-completion marker, while deterministic event identifiers
make repeated repair idempotent. Startup scans every unaudited record and appends only missing events;
a client retry provides the same repair path. Repair never revalidates, executes, indexes, or exposes
the proposed correction.

General logs and traces use allow-listed structured fields. They exclude raw rows, uploaded file contents, full prompts/responses, credentials, and hidden reasoning. SQL belongs in the protected product audit record—not generic logs—and may be hashed/redacted further by policy.

HTTP telemetry cannot accept arbitrary fields. It records only a validated/generated request ID,
method, route template, status code, outcome category, and duration. It never records the raw URL,
query string, headers, request/response body, exception text, SQL, feedback correction, prompt, or row
value. Server failures return a generic response while retaining the correlation ID. RED metric labels
exclude request IDs and path values to avoid high-cardinality or private dimensions. Request duration
and span completion occur after the final streamed response body or disconnect, not merely after SSE
headers are sent.

Production requires durable application metadata. The service refuses to start in production when
the restricted PostgreSQL DSN is absent. `make compose-up` waits for PostgreSQL and reapplies the
idempotent application migration, covering existing volumes as well as fresh bootstrap volumes.

## Threat-to-control map

| Threat | Primary controls |
|---|---|
| User requests `DROP`, `UPDATE`, or data exfiltration | AST allow-list, source read-only role, approval gate, audit |
| Model emits unsafe or obfuscated SQL | Treat output as untrusted, dialect parser, single-statement rule, function policy |
| Prompt injection in schema/docs/CSV | Classified evidence, structured prompts, no evidence-driven authority, deterministic validation |
| Expensive join or runaway query | Approved relationships, EXPLAIN policy, timeout, row/resource limits |
| Schema changes after approval | Immutable catalog version binding and pre-execution drift check |
| Credential leakage | Separate roles, encrypted store, opaque references, redaction, no prompt/log inclusion |
| CSV path or formula injection | Generated paths, traversal/symlink checks, text rendering, safe export encoding |
| Cross-workspace retrieval | Workspace filters at every query plus ownership checks and isolation tests |
| Feedback poisoning | Review queue; only approved examples enter retrieval/evaluation |

## Security verification

Release testing includes malicious write requests, stacked statements, comments/encoding tricks, dangerous functions, unknown objects, Cartesian joins, prompt injection in every evidence source, oversized/malformed files, path traversal, workspace isolation, schema drift, approval replay, log redaction, and formula-injection exports.

### Manual SQL and assistant proposals

Studio accepts one catalog-bound DuckDB SELECT. The manual planner resolves columns
and declared equality joins, then delegates to the existing policy validator. Approval
belongs to the validated revision. The DuckDB connection allows the active collection's
file paths, disables external access and locks its configuration. The execution adapter
applies a timeout and row cap independently of any LIMIT in the user's SQL. Each CSV connection also has a configurable memory limit (256 MB by default), one worker thread, and no disk spill. Staged previews expose at most five data records, twelve visible columns and 160 characters per cell. They exclude fields marked sensitive. Preview rows are separate from catalog metadata and model inputs.

Local suggestions stay within the application. Users who select Bedrock submit their
prompt, draft SQL and eligible schema names. Returned rows are excluded from the model
request. The assistant has no approval or execution tool.

History operations scope session reads and visibility changes to one workspace.
Removing a history entry retains the audit, command and approval records. Local
development has no user authentication; workspace IDs are not an authentication
boundary for an untrusted multi-user deployment. Before a historical query is reopened,
the server compares each managed file with its stored digest and verifies the live catalog.
Search terms are sent in the request body so SQL fragments stay out of request URLs.

## Saved chart and export boundaries

The default record contains the reviewed SQL and execution metadata. An explicit per-save choice can retain up to ten chart labels and numeric values. These values belong to the workspace and may be sensitive. They stay out of prompts and ordinary telemetry. Full result pages and CSV exports require the exact successful execution revision and a live bounded result buffer. A source change prevents a refresh. Refresh requires fresh validation and one-run approval. Local mode uses the existing workspace boundary and has no end-user authentication.

### Settings visibility

The read-only settings response includes the configured row, timeout and upload limits, the metadata storage mode and whether the SQL Studio model is configured. It excludes credentials, connection strings, model identifiers and filesystem paths. Workspace preferences cannot change validation, approval or execution policy.

### Local AI provider credentials

AI Providers settings are limited to a loopback installation. The server rejects provider operations in production and rejects browser origins outside its loopback allowlist. Run the local API directly on loopback. Keep it off reverse proxies and shared hosts. Dialog credentials reside in API process memory and are discarded on restart. A local operator may separately configure an initial provider via environment variables. Provider information returned by the API excludes credentials. Configuration validation uses a generic error to prevent reflecting malformed secrets.

Inference contacts the explicitly selected provider's official endpoint, or a loopback Ollama endpoint. HTTP proxies from environment variables are disabled for these calls. The transport validates typed output locally. It retries only connection establishment and uses one overall deadline. SQL suggestions still require deterministic validation and explicit execution approval.
