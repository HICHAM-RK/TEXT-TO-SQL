# SQL Studio verification

The shared workspace opens SQL Studio at [the local app](http://localhost:5173/#sql).
Inspect and approve a CSV collection first. The checked-in demo under `data/demo/sales.csv`
supports the revenue-by-region example. AI Analysis can open its candidate in Studio.

## Reference and differences

Stitch project `9538267694280435357`, final screen `node_5549186182961898147`,
1440 × 1024. Stitch returned HTML and an empty screenshot field. The reference pictures
render the [archived HTML](../screens/sql-studio/source.html) at that viewport.
The reference uses fictional sales tables, a populated PostgreSQL query and sample
financial totals. The implementation uses approved CSV metadata, the DuckDB dialect
and actual bounded results. Empty editors start blank. The editor adds an accessible
copy action, a visible approval step and an explicit provider selector.

| State | Stitch HTML rendering | Local app |
|---|---|---|
| Results | [Reference](reference-results.png) | [Actual](studio-results.png) |
| Visualization | [Reference](reference-chart.png) | [Actual](studio-chart.png) |
| Execution details | [Reference](reference-details.png) | [Actual](studio-details.png) |
| Assistant | [Reference](reference-suggestion.png) | [Proposal](studio-suggestion.png) |

[Side by side](side-by-side.png) · [Overlay](overlay.png) · [Pixel differences](difference.png) · [Mobile](studio-mobile.png)

## Implementation and boundaries

| Area | Behavior and ownership |
|---|---|
| Shell and context | App.tsx, AnalysisWorkspace.tsx and WorkspaceShell.tsx supply navigation, approved source and original analysis. Workspace theme and compiled tokens control the Studio frame. |
| Editing and schema | SqlStudio.tsx, StudioSidebars.tsx and SqlEditor.tsx provide searchable fields and types, insertion, resizable panels, a multi-tab editor, copy, format, save and restore. Saved drafts last for the current source session. CSV does not provide authoritative primary keys. |
| Dependencies | CodeMirror state, view, SQL language, history, completion and highlighting packages provide structured editing and keyboard behavior. Lezer identifies SQL token classes. sql-formatter formats the draft locally. |
| Validation and execution | studio_sql.py resolves the manual artifact. routes/studio.py and reviewed_queries.py reuse the reviewed session lifecycle. csv_duckdb.py restricts file access, checks the statement and enforces execution bounds. Only approved CSV collections are executable. |
| AI assistance | StudioAssistant.tsx, api.ts, the Studio routes and config.py implement generation, explanation, proposed edits, fixes and optimization. Local tools handle reviewed examples, simple filters and limits, common syntax repairs and readability. Broader proposals require a configured model and subsequent server review. No performance gain is asserted. |
| Results | StudioResults.tsx renders sorted and paginated bounded results, a chart for compatible columns, axis/type selection, SVG and CSV export and session details. Insight persistence is unavailable. |
| Safety | Server validation rejects unsupported statements, schema or joins. Editing clears validation. Execution requires explicit approval for that session and revision. CSV execution uses isolated DuckDB reads. PostgreSQL application storage and contract tests do not constitute a user-facing PostgreSQL connector. |
| Documentation and tests | Product spec, domain model, architecture, security and evaluation docs describe the contract. test_studio.py and query-workflow.spec.ts exercise backend and browser behavior. |

The browser tests use the demo sales CSV and a generated paging fixture. Third-party
model integration was tested with a stubbed provider. Live AWS inference was not exercised.

## Verification results

- The full `make check` run passed the floor guard, Ruff, mypy (111 files), PostgreSQL contracts, backend and architecture tests (226 passed, 92% coverage), evaluation smoke test, frontend lint and production build, Astryx doctor, browser tests, Markdown links and dependency audits.
- All 20 browser tests passed. Three directly exercise SQL Studio. Automated accessibility scans ran on the desktop result and mobile editor states. These checks cover those states, rather than a full manual assistive-technology audit.
- The production build reported a bundle-size advisory. Frontend lint reported warnings on generated declarations and React effects. Astryx doctor reported three warnings involving external fonts and component/style conventions. The Python audit excluded the unpublished application package and reported no known vulnerabilities in audited dependencies. npm reported zero vulnerabilities.
- A separate smoke test on the local development URL uploaded the demo CSV, approved its catalog, entered manual SQL, confirmed one execution and received three regional totals. Both side panels closed and reopened. The smoke-test source was deleted afterward.
- The final 1440 × 1024 comparison was captured after reducing toolbar padding and increasing chart label space. The shell, column boundaries and vertical start of results align closely. Differences include the data and schema, button and tab styling, a visible result count below the grid and the provider control above the assistant input.
