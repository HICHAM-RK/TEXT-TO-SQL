# Stage 2 CSV Vertical Slice

## Task 1: Upload a CSV and return its inferred catalog

**Description:** Add an application service and FastAPI command that persist one validated CSV in a workspace, create a reviewing CSV Data Source, introspect it through `CsvDuckDBAdapter`, and return structural catalog metadata only.

**Acceptance criteria:**

- [x] A valid CSV upload returns a reviewing Data Source and inferred relation/field types.
- [x] Oversized, malformed, unsupported, and cross-workspace inputs fail without retaining a partial file.
- [x] The response excludes CSV rows, local paths, and implementation credentials.

**Verification:**

- [x] Focused tests: `cd apps/api && uv run pytest tests/application/test_csv_sources.py tests/api/test_csv_sources.py`
- [x] Type/lint: `make lint-api`

**Dependencies:** Existing `LocalCsvFileStore`, `CsvDuckDBAdapter`, and domain contracts.

**Files likely touched:**

- `apps/api/src/text_to_sql_api/application/csv_sources.py`
- `apps/api/src/text_to_sql_api/api/routes/csv_sources.py`
- `apps/api/src/text_to_sql_api/api/main.py`
- `apps/api/tests/application/test_csv_sources.py`
- `apps/api/tests/api/test_csv_sources.py`

**Estimated scope:** Medium

## Task 2: Review and activate the uploaded CSV source

**Description:** Add the explicit catalog review command that activates a source only when the current workspace and catalog version match.

**Acceptance criteria:**

- [x] Matching review activates the exact catalog version.
- [x] Wrong workspace, source, or catalog version cannot activate the source.
- [x] Repeated activation is deterministic and does not create a new catalog.

**Verification:**

- [x] Focused application and route tests pass.
- [x] `make lint-api` passes.

**Dependencies:** Task 1

**Estimated scope:** Small

## Checkpoint: Active CSV source

- [x] Focused API tests pass
- [x] Upload/security failure cases pass
- [x] API response inspection confirms no raw rows

## Task 3: Create, approve, and execute the reviewed demo query

**Description:** Add process-local Query Session commands for the versioned reviewed revenue query, exact approval, and one bounded DuckDB execution.

**Acceptance criteria:**

- [x] Unsupported questions abstain instead of producing guessed SQL.
- [x] The reviewed query reaches `awaiting_approval` with matching evidence, plan, validation, and fingerprint.
- [x] Execution requires and consumes the exact server-side approval once.

**Verification:**

- [x] Application and route lifecycle tests pass.
- [x] A replayed execution is rejected before the adapter runs.

**Dependencies:** Task 2

**Estimated scope:** Medium

## Task 4: Replace the matching prototype fixtures with API-backed state

**Description:** Wire the existing Astryx workflow to upload, review, query-session, approval, and result commands without allowing local UI state to manufacture validation or execution success.

**Acceptance criteria:**

- [x] The golden CSV journey works at desktop and mobile widths.
- [x] Approval and execution controls follow API state and expose useful failures.
- [x] Frontend build, lint, Astryx doctor, and browser checks pass.

**Verification:**

- [x] `make lint-web build-web doctor-web`
- [x] Controlled browser journey at 320, 390, 768, 1024, and 1440 px

**Dependencies:** Task 3

**Estimated scope:** Medium

## Checkpoint: Golden CSV journey

- [x] Browser journey succeeds only through server approval
- [x] Consumed approval cannot be replayed
- [x] Results remain bounded

## Task 4A: Export a completed bounded result safely

**Acceptance criteria:**

- [x] Export is unavailable before successful execution.
- [x] Export serializes the bounded result as UTF-8 CSV.
- [x] String cells beginning with spreadsheet-formula markers are neutralized.

## Task 4B: Delete a CSV source explicitly

**Acceptance criteria:**

- [x] Deletion is workspace-scoped and requires an explicit confirmed user action.
- [x] The uploaded file and managed DuckDB adapter state are removed.
- [x] A typed, allow-listed source-deletion audit event is appended.

## Task 5: Run the Stage 2 security checks and five-axis review

**Description:** Review correctness, readability, architecture, security, and performance; run the complete repository gates and update only Stage 2 documentation that changed.

**Acceptance criteria:**

- [x] No unresolved critical or required review findings.
- [x] `make check` passes without constraint exceptions.
- [x] Completion claims are limited to the demonstrated single-CSV vertical slice.

**Verification:**

- [x] Mutation check catches removal of workspace or approval binding.
- [x] Full diff and generated artifacts contain no uploaded data or credentials.

**Dependencies:** Tasks 1–4

**Estimated scope:** Small

## Checkpoint: Complete

- [x] All vertical-slice tasks complete
- [x] All single-CSV slice acceptance criteria proven

## Task 6: Add a second CSV to one reviewing source

**Acceptance criteria:**

- [x] A second workspace-owned CSV joins the same Data Source aggregate.
- [x] Re-introspection returns both relations under a new catalog version.
- [x] Additions to active or cross-workspace sources fail without retaining a file.

## Task 7: Propose relationships without approving them

**Acceptance criteria:**

- [x] Shared field names produce visible proposals, not approved relationships.
- [x] Proposal identifiers are deterministic for the exact structural mapping.
- [x] Raw CSV rows remain absent from proposal and catalog responses.

## Task 8: Review relationships explicitly

**Acceptance criteria:**

- [x] Activation records only the exact proposal identifiers selected by the user.
- [x] Unknown proposal identifiers fail closed.
- [x] A repeated review cannot change the relationships of an active catalog.

## Task 9: Execute an approved reviewed join

**Acceptance criteria:**

- [x] The reviewed segment-revenue question uses the exact approved relationship.
- [x] The same question without that relationship abstains and never reaches explain or execute.
- [x] Exact approval remains single-use and bounded.

## Task 10: Multi-file relationship UI

**Acceptance criteria:**

- [x] The user can add another CSV before activation.
- [x] Relationship proposals are selectable and visibly unapproved by default.
- [x] Desktop and mobile browser journeys reach joined results only after relationship and SQL approval.

## Task 11: Adversarial multi-file lifecycle

**Acceptance criteria:**

- [x] An unrelated or absent approved relationship cannot ground a multi-relation Query Plan.
- [x] Cross-workspace and active-source file additions fail before persistence.
- [x] Deletion removes every file in the collection and records one typed audit event.
- [x] File addition, review, and deletion serialize per source so catalog activation cannot race re-introspection.
- [x] Traversal-shaped submitted filenames are rejected before persistence.
- [x] Partial multi-file deletion can be retried without failing on files already removed.
- [x] A relationship-path condition mutation is caught by the focused domain and application tests.
