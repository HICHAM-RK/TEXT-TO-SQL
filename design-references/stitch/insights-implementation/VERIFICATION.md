# Saved Insights verification

Open [Saved Insights](http://localhost:5173/#insights) locally. Start with a completed AI Analysis, SQL Studio or Query History result and select **Save insight**. A new workspace starts with an empty library.

## Reference and scope

The dedicated branch is `archive/google-stitch-redesign`. Local commit `4e8736b` checkpoints the verified Query History phase. The [Query History report](../history-implementation/VERIFICATION.md) records its tests and limitations.

Google Stitch project `9538267694280435357`, screen `node_10954599661753751864`, supplied the [desktop HTML](../screens/saved-insights/source.html) at 1440 × 1024. The screenshot field was empty. The reference captures here render that HTML at its native size. The reference's screen-state controls are design review aids. In the application, the contents of the library, navigation and actions determine which screen appears.

## Runtime and storage

| Existing capability | Saved Insights behavior |
| --- | --- |
| Approved CSV catalog, version and uploaded-file checks | Reopening resolves the original source. Refresh validates the captured SQL against the same source and catalog version. |
| Reviewed candidate, one-run approval and bounded executor | Saving creates an independent artifact from a successful session. Refresh asks for approval and updates the artifact only after successful execution. |
| History projection and application metadata database | Insight ownership, original query, immutable provenance, latest run metadata, timestamps and chart configuration use a separate record in the same database. History hiding leaves that record accessible. Version checks protect concurrent edits. |
| Ephemeral bounded results and CSV export | A live snapshot can show a results table and download a CSV. After restart the stored summary remains available. A revised session cannot supply another revision's rows. |
| Analysis and Studio charts | Preview points derive from returned rows. The saved configuration identifies the chart kind, axes, sort and window. Users can opt in to retaining up to ten labels and values, allowing the saved chart to survive restart. A table or incompatible result has a labeled fallback. SVG downloads use the displayed series. |
| Result observations | A complete comparable series can identify its leading group. Partial results show a scoped summary. The current backend provides no model-authored post-execution narrative. |
| Local workspace context | Access follows the existing workspace scope. End-user accounts, workspace sharing, automatic scheduled refresh and alternate database connectors are outside this implementation. |

PostgreSQL mode requires the idempotent application metadata migration. Memory mode lasts for the API process. Source removal blocks future refreshes and leaves saved metadata and explicitly retained points available. Delete requires confirmation and leaves the original reviewed query in history. Library search uses the request body. Searching, sorting and pagination operate on workspace metadata in memory, which limits scalability for large workspaces.

## Changed files

- Backend domain, service, repository and routes are in `apps/api/src/text_to_sql_api/{domain,application,adapters}/saved_insight*.py` and `api/routes/insights.py`. Composition and registration are in `api/main.py` and `api/routes/__init__.py`.
- PostgreSQL uses `infra/postgres/migrations/001-stage6-application-metadata.sql`. API and restart coverage live in `apps/api/tests/api/test_saved_insights.py` and `apps/api/tests_postgres/test_execution_claim_store.py`.
- Routing and requests use `apps/web/src/{App.tsx,api.ts}` and `stitch/WorkspaceShell.tsx`. Peak metrics reuse the shared chart data module in `stitch/chart-data.ts`. Library, detail, chart, save form and management dialogs live in `stitch/insights/`. The save control is shared by `stitch/AnalysisWorkspace.tsx`, `stitch/studio/StudioResults.tsx` and `stitch/history/HistoryDetail.tsx`.
- Browser verification lives in `apps/web/e2e/insights.spec.ts`. Product, architecture, domain, evaluation, security and implementation-plan documents describe the delivered behavior.
- No new package dependencies. The implementation uses the existing database driver, Astryx components, Lucide icons, SVG renderer primitives and Playwright tooling.

## Visual review

The native reference and application share the sidebar, introduction strip, search and filter toolbar, three-column card grid, detail actions, chart and evidence columns. Comparing the first capture exposed a short empty panel, missing metric treatment and missing detail action icons. The subsequent pass adjusted panel height, typography, icon treatment, card padding and source metadata.

The reference uses fictional multi-month revenue, top-customer and product-mix data. The browser test saves real regional revenue from the project's sales fixture through three entry points. Chart values and labels, dates, result count and source names follow the actual runs. The application uses the shared workspace header and accessible native selects. The detail view places delete confirmation directly below the action row, and library cards open a confirmation dialog. Card heights vary with real content. Mobile navigation folds the rail and the detail panels stack vertically.

## Checks and captures

| State | Stitch and application side by side | Full-size application |
| --- | --- | --- |
| Populated library | [Compare library](compare-library.png) | [Library](insights-library.png) |
| Insight detail | [Compare detail](compare-detail.png) | [Detail](insights-detail.png) |
| Empty library | [Compare empty library](compare-empty.png) | [Empty library](insights-empty.png) |
| Delete confirmation | [Compare confirmation](compare-delete.png) | [Confirmation following an unavailable source](insights-delete.png) |

[Mobile library](insights-library-mobile.png) and [mobile detail](insights-mobile.png) show the 375px layout. The browser test checks horizontal overflow after layout settles at 320, 375, 768, 1024 and 1440px. Desktop axe checks cover the populated library and detail.

Additional browser captures cover [saving](insights-saving.png), [list view](insights-list.png), [no matches](insights-no-results.png), [retrieval error](insights-retrieval-error.png), [refresh in progress](insights-refreshing.png), [successful refresh](insights-refreshed.png), [failed execution](insights-refresh-failed.png) and [unavailable original source](insights-unavailable.png).

The end-to-end fixture uploads the repository's sales CSV. It monitors execution requests during saves, checks the rendered North region and the exported CSV and SVG, returns to Analysis and Studio, verifies persistence across reloads, edits a title, cancels and approves refreshes and deletes an insight. Removing the fixture's file between validation and execution exercises a real failed refresh. Only the retrieval-error check injects an HTTP failure. Delays in the saving and refreshing checks hold actual requests to expose transient states.

The API and PostgreSQL contract suite passed 227 tests with 91.49% coverage, including architecture boundaries. Evaluation smoke passed. The PostgreSQL restart case reopens a saved artifact with its retained chart and unavailable full rows. Separate assertions check stale artifact versions, SQL revision changes, workspace isolation and chart sorting and offsets. The floor guard, Ruff, mypy, frontend lint, production build and Astryx doctor passed. Existing project lint, bundle-size and Astryx warnings remain. A standalone browser opened the local library against the development API.

The full `make check` run passed all 23 browser tests, Markdown links and dependency audits. npm reported zero vulnerabilities. pip-audit found no known vulnerabilities in audited dependencies and skipped the local application package, which is not distributed on PyPI. The deployment remains local on `archive/google-stitch-redesign`.
