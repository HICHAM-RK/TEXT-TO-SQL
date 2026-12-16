# Query History

Open [Query History locally](http://localhost:5173/#history). The previous phase is the
SQL Studio checkpoint `8d34d1b` on `archive/google-stitch-redesign`.

## Design verification

Google Stitch project `9538267694280435357`, screen `node_13874227780729681672`,
returned the approved Query History HTML and an empty screenshot field. The downloaded
HTML matched the archived source. The reference captures render its page and interaction
states at the declared 1440 × 1164 viewport. The source includes the sidebar, summary
cards, filters, horizontally scrollable table, right-side inspector, empty and pending
states, and delete confirmation. The shared workspace theme supplies fonts, surfaces,
pastel card colors, borders and spacing. Source metadata, typography, tokens and asset
inventory are archived with the [Stitch source](../screens/query-history/source.html).

| State | Stitch rendering | Application |
|---|---|---|
| Populated with details | [Reference](reference-populated.png) | [Actual](history-populated.png) |
| Loading | [Reference](reference-loading.png) | [Actual](history-loading.png) |
| Empty workspace | [Reference](reference-empty.png) | [Actual](history-empty.png) |
| No matching records | [Reference](reference-no-results.png) | [Actual](history-no-results.png) |
| Delete confirmation | [Reference](reference-delete-confirmation.png) | [Actual](history-delete.png) |
| Failed execution | | [Actual](history-failed.png) |
| Mobile | | [Actual](history-mobile.png) |

[Side by side](side-by-side.png) · [Overlay](overlay.png) · [Pixel differences](difference.png)

The initial comparison led to a wider desktop search field, tighter summary spacing,
separate icon surfaces and a success rate calculated from the actual counts. The
reference’s demonstration-state toggle is replaced by real request and database states.
The table scrolls within its container and the details panel stacks on a narrow viewport.
Actual titles, SQL length and row counts change the height of the table and detail cards.
The SQL viewer uses the existing syntax-highlighted component and keyboard-accessible copy action.

## Backend and persistence assessment

| Capability before this phase | Change and current boundary |
|---|---|
| AI and Studio shared a reviewed-session store with source identity, question, candidate SQL, state and result summary. | The history projection reuses those records. It excludes schema-sampling sessions. The Studio title derives from the actual draft SQL. |
| Progress events persisted execution start, finish and failure. | Duration uses the recorded execution events. Unexecuted candidates have no duration. The date column uses the session's last recorded transition. |
| Session, progress and bounded result-page reads existed. | Details use the original session ID. Expired rows leave the durable counts and SQL available. A results disclosure shows at most ten historical rows and a compatible chart reconstructed from those values. |
| An analysis retained its question and SQL. | Continue analysis restores that workspace session. Multi-turn conversation memory, saved chart settings and model-authored insight artifacts are unavailable. A deterministic observation is labeled as such. |
| The collection and approved catalog were identifiable. | Historical actions resolve the exact source and version, verify managed upload digests and check the live catalog. Missing or changed data produces an error before a new run. Deleted sources retain their historical identifier. |
| No workspace history list, search or deletion existed. | Workspace list/search supports question, title and SQL search, source, status, type and UTC date filters, time ordering and a session-ID tie-breaker for cursors. Each response exposes up to 50 records; the UI requests five. Counts summarize all visible records. The local-first reader currently filters projected metadata in the application, with workspace-linear scan cost. |
| PostgreSQL metadata was optional, with in-memory stores by default. | History follows the same configuration. PostgreSQL retains visibility changes and summaries across restarts. Memory mode survives browser refreshes and resets on API restart. No result rows or credentials are added to durable storage. |
| No history-specific retention policy existed. | Confirmed deletion hides the entry while preserving its underlying approvals, audit and session record. Existing installations must run the idempotent application migration to add the visibility flag. |
| A session could be reviewed and executed once. | Run again copies its exact SQL into a new source-bound reviewed session. It appears as a SQL Studio revision in history. Execution requires fresh validation and explicit approval. Save insight is unavailable. |

## Changed files

- Backend projection and routes: `application/query_history.py`, both reviewed-query repository adapters, `api/routes/history.py`, route registration and `api/main.py`.
- Data verification: `application/csv_sources.py`, `api/routes/csv_sources.py`; persistence: `infra/postgres/migrations/001-stage6-application-metadata.sql`.
- Workspace presentation: `apps/web/src/stitch/history/`, `App.tsx`, `stitch/WorkspaceShell.tsx`, `api.ts`, `useCsvJourney.ts`, `stitch/AnalysisWorkspace.tsx` and `stitch/studio/SqlStudio.tsx`.
- Tests: `apps/web/e2e/history.spec.ts` and `apps/api/tests_postgres/test_execution_claim_store.py`.
- Contracts and planning: product spec, domain model, security model, architecture, evaluation plan, root implementation plan and this report. No new runtime dependencies.

## Verification results

The final `make check` passed. The backend and PostgreSQL contract run passed 226 tests
with 91.37% coverage. Evaluation smoke, architecture rules, the floor guard, Ruff,
mypy, frontend lint and production build, Astryx doctor and Markdown links passed.
All 22 browser tests passed. The two history scenarios cover real AI and manual runs,
source filtering, time ordering, keyset paging, details and copying SQL, source loss,
safe re-execution and hiding an entry. Desktop and mobile accessibility scans reported
zero violations in the tested states. PostgreSQL restart checks verified that stored
summaries survived row-cache expiry and that confirmed deletion stayed hidden across
another restart while the original audit-relevant snapshot remained readable.

A separate smoke run on the local development URL recorded an approved demo CSV query
and opened its three historical result rows in a browser. The smoke record was hidden
and the demo source removed after verification. Both dependency audits reported zero
known vulnerabilities in the packages they could check. The unpublished local Python
package was excluded by pip-audit. Nonblocking project warnings remain for external
fonts, Astryx styling conventions, existing lint advisories and production bundle size.
