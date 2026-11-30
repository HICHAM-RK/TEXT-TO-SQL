# Stage 7 Five-Axis Review

## Scope

Review of the production web integration from CSV onboarding through question submission, progress,
SQL revision, approval, bounded execution, paged results, feedback, responsive presentation, and CI
browser coverage.

## 1. Correctness

- Catalog activation and question submission are separate authoritative commands; unsupported
  questions and unapproved joins visibly abstain without exposing execution.
- Session creation, SQL revision, approval, execution, and feedback carry stable per-command
  idempotency keys. Resetting starts a new command scope rather than replaying an earlier session.
- The workflow indicator is derived from server progress and session state, so blocked and abstained
  paths no longer appear to await approval.
- SQL revisions create a new candidate, rerun validation, and require fresh approval. Results load
  from the bounded paging endpoint and expose unavailable rows honestly.

Result: pass; no unresolved required findings.

## 2. Readability and simplicity

- Transport contracts stay in `api.ts`, journey orchestration stays in `useCsvJourney.ts`, and
  progress, revision, and feedback presentation are isolated in `QueryTrustControls.tsx`.
- The composer and empty states use phase-specific language rather than one generic chat or error
  surface. Unused presentation props were removed from `QueryConversation`.
- A mutation review temporarily selected every proposed relationship by default; the adversarial
  browser test failed at the expected assertion, proving the test guards the opt-in relationship
  invariant. The mutation was restored before the final gate.

Result: pass; no unresolved required findings.

## 3. Architecture

- The frontend consumes the Stage 6 API as authoritative state and does not manufacture validation,
  approval, result, feedback, or progress outcomes.
- The fixed Understand → Retrieve → Plan → Validate → Explain → Await approval → Execute workflow
  remains intact. RAG evidence remains visible but cannot bypass validation or approval.
- Playwright starts isolated real API and Vite servers, uses temporary upload roots, and removes test
  artifacts during teardown. CI installs the API and browser dependencies before running the same
  suite.

Result: pass; no unresolved required findings.

## 4. Security and privacy

- Uploaded rows stay in the CSV/DuckDB boundary; progress UI explicitly renders only safe server
  events and result paging remains bounded to 100 rows per request.
- Cross-workspace session reads return `404`; an ambiguous response retries the same idempotency key
  and replays the same server session instead of duplicating work.
- Missing source data produces a terminal safe failure, consumes the execution path, and never
  restores a run action. Feedback corrections remain pending and non-retrievable until review.
- Dependency audits report no known Python or npm vulnerabilities.

Result: pass; no unresolved required findings.

## 5. Performance and verification

- Result pagination is exercised with 125 grouped rows, including the second page; the UI never
  fetches an unbounded result set.
- Seven browser tests cover success, SQL approval invalidation, feedback, unsupported questions,
  unapproved relationships, retry replay, workspace isolation, pagination, execution failure,
  accessibility, console behavior, and responsive screenshots at 320, 375, 768, 1024, and 1440 px.
- Full local `make check` passed: 223 backend/PostgreSQL tests at 91.54% coverage, evaluation smoke,
  frontend lint/build, Astryx doctor, seven Playwright tests, link checks, and both dependency audits.
- The generated Astryx theme still emits non-blocking font/provenance warnings, and Vite reports a
  390 KB gzip main bundle. Both are visible follow-up optimization work, not correctness or release
  blockers for this integration stage.

Result: pass locally and in remote CI run `46444550771`.

## Review conclusion

Stage 7 satisfies the implemented production-web requirements and has no unresolved required review
findings. GitHub Actions run `46444550771` passed backend quality, frontend quality, and repository
hygiene for the reviewed implementation head.
