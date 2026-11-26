# Implementation Plan: Stage 2 CSV Vertical Slice

## Overview

Complete the next approved implementation stage by turning the existing CSV file store and DuckDB adapter into one real, reviewable product path. A user uploads a CSV, inspects its catalog, activates the source, and runs one server-owned reviewed read query through exact approval and bounded execution. Arbitrary natural-language generation, arbitrary SQL validation, Strands, RAG, and PostgreSQL remain later stages.

## Architecture Decisions

- FastAPI routes remain transport-only; CSV onboarding and query-session behavior live in application services.
- Uploaded bytes cross the browser/API boundary once, are persisted through `CsvFileStore`, and never enter logs, model inputs, or API responses.
- Stage 2 execution is restricted to a server-owned reviewed query artifact. User-authored SQL is not accepted until the Stage 5 validator exists.
- Server state is authoritative. The web app renders source, validation, approval, and execution states returned by the API.
- Initial persistence is process-local behind application services; durable application storage is introduced with the later API/audit stage.

## Task List

### Phase 1: CSV onboarding

- [x] Task 1: Upload a CSV and return its inferred catalog
- [x] Task 2: Review and activate the uploaded CSV source

### Checkpoint: Active CSV source

- [x] Focused API tests pass
- [x] Oversized, malformed, and cross-workspace requests fail closed
- [x] No raw CSV rows appear in the API response

### Phase 2: Reviewed query execution

- [x] Task 3: Create, approve, and execute the reviewed demo query
- [x] Task 4: Replace the matching prototype fixtures with API-backed state

### Phase 3: Source and result lifecycle

- [x] Task 4A: Export completed bounded results with spreadsheet-formula safeguards
- [x] Task 4B: Explicitly delete the source, derived state, and append a typed audit event

### Checkpoint: Golden CSV journey

- [x] Browser flow reaches results only after server-side approval
- [x] Repeated execution cannot reuse a consumed approval
- [x] Result and failure states remain bounded and user-safe

### Phase 3: Review

- [x] Task 5: Run the Stage 2 security checks and five-axis code review

### Checkpoint: Complete

- [x] `make check` passes without weakening `CONSTRAINTS.md`
- [x] The single-CSV vertical-slice acceptance criteria are demonstrated and documented

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Stage 2 accidentally exposes arbitrary SQL before deterministic validation exists | High | Accept only a server-owned reviewed query artifact; reject user SQL fields |
| Upload handling buffers large files in memory | High | Stream with an explicit byte limit into application-owned storage |
| Process-local source state is mistaken for production persistence | Medium | Keep the service boundary explicit and document the limitation |
| UI enables execution from local state | High | Enable approval and execution only from API-returned states |

## Open Questions

None for this slice. The scope and seams are derived from the approved product, architecture, security, and implementation documents.

## Stage 2 completion

The vertical slice now proves single-file and multi-file CSV sources, explicit relationship review, joined execution through an approved relationship, abstention when that relationship is not approved, and safe multi-file deletion. Desktop and mobile browser journeys also verify that joined results appear only after relationship and exact SQL approval.

### Phase 4: Multi-file relationship slice

- [x] Task 6: Add a second CSV to one reviewing Data Source and re-introspect a new catalog version
- [x] Task 7: Propose shared-field relationships without approving them automatically
- [x] Task 8: Review an exact relationship selection and activate that catalog
- [x] Task 9: Execute one hand-authored reviewed join only through an approved relationship
- [x] Task 10: Add multi-file upload and relationship review to the Astryx journey
- [x] Task 11: Prove unapproved joins, cross-workspace additions, and multi-file deletion fail safely
