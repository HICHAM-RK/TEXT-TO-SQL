# Stage 5 Five-Axis Review

## Scope

Review of SQLGlot parsing and object resolution, reviewed function and sensitive-field policy,
approved join enforcement, bounded source planning, candidate revision, exact approval binding,
and the running reviewed-query API integration.

## 1. Product and workflow correctness

- The fixed workflow remains Understand → Retrieve → Plan → Validate → Explain → Await approval
  → Execute.
- Both generated and user-edited SQL use the existing `CandidateValidator` seam.
- `POST /query-sessions/{id}/sql-candidates` creates a new immutable revision, reruns the full
  validator, clears prior approval and results, and exposes a blocked or approval-ready state.
- The previous reviewed-query provisional-pass shortcut was removed; the running CSV flow now
  uses the same parser-backed validator as the Stage 4 workflow boundary.

Result: pass; no unresolved required findings.

## 2. Trust and safety invariants

- Exactly one analytical query is accepted. DDL, DML, transaction, session, copy/export,
  extension, administrative, locking, `SELECT INTO`, malformed, stacked, and commented SQL is
  rejected before source planning.
- Catalog grounding rejects unknown relations and columns, schema/catalog-qualified bypasses,
  wildcard projection, fields outside the approved Query Plan, and unauthorized sensitive fields.
- Every join must use the complete approved key, reject `OR` weakening and Cartesian joins, and
  connect the relation introduced by that join.
- A reviewed analytical-function allow-list blocks file, network, scanner, dynamic, and unknown
  functions by default.
- Source planning is non-executing, time-bounded, sanitized on failure, and fails closed when a
  required row or byte estimate is missing or over policy.

Result: pass; schema-qualified object and disconnected-join bypasses found during review were
fixed and covered by regression tests.

## 3. Architecture and replaceability

- Domain and application ports remain independent of SQLGlot, DuckDB, FastAPI, Strands, and
  provider SDKs.
- SQLGlot remains an adapter behind `CandidateValidator`; source-specific behavior remains behind
  `DataSource`.
- The application receives a validator factory at the composition root and does not import the
  SQLGlot adapter.
- Candidate, plan, source, catalog, semantic, policy, validation, and approval bindings are checked
  at their owning boundaries; current versions are rechecked immediately before execution.

Result: pass; no unresolved required findings.

## 4. Tests and evaluation evidence

- `make check`: 194 tests passed with 90.47% total backend coverage.
- The validator adversarial suite covers all SQL safety-pipeline categories and confirms unsafe SQL
  never reaches source planning or execution.
- Application and HTTP tests prove a malicious edit creates revision 2, clears approval, becomes
  blocked, and cannot execute; a safe revision re-enters approval with a revision-specific ID.
- SQL, source, catalog, semantic, and policy drift have binding regression coverage.
- Ruff, formatting, strict mypy, evaluation smoke, frontend lint/build, Astryx checks, Markdown
  links, and repository floor checks pass.

Result: pass; no unresolved required findings.

## 5. Operations, privacy, and dependency health

- Source planning has a reviewed timeout and emits only sanitized failure warnings.
- Validation reports contain check identifiers and safe warnings, not source exceptions, raw rows,
  credentials, prompts, or hidden reasoning.
- Execution remains separately bounded by timeout and row limits and still requires a consumed,
  exact approval.
- Python and npm audits report no known dependency vulnerabilities.
- Existing non-blocking frontend font-proof, generated-theme stylesheet, and bundle-size warnings
  are unchanged by this backend stage.

Result: pass; no unresolved required findings.

## Review conclusion

Stage 5 satisfies its implementation and verification criteria. Pull request CI run
`46012810086` passed backend quality, frontend quality, and repository hygiene before the final
review-evidence update.
