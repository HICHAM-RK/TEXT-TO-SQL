# Schema Explorer · 6 December 2026

The implementation is local on `archive/google-stitch-redesign`. The [Data Sources review](../data-sources-implementation/VERIFICATION.md) precedes checkpoint `c6b0ec2`. That phase established one active CSV collection, file review, relationship approval and deletion. Reloading the browser still clears the selected collection.

## Try the flow

1. Open [Data sources](http://127.0.0.1:5173/#sources). Choose **Add source** and upload [orders.csv](../../../data/demo/orders.csv). Inspect it and add [customers.csv](../../../data/demo/customers.csv) before approval.
2. Select the proposed customer ID relationship and approve the catalog. Choose **Explore schema** or use the [Schema explorer](http://127.0.0.1:5173/#schema) sidebar link in that tab.
3. Drag tables, pan the canvas, zoom, fit, reset the layout or collapse columns. Search by table or column. The count and edges follow the filtered set. Selecting a table highlights its neighbors. The ellipsis opens inspection actions. Table view supports expanding the collection and individual tables.
4. Inspect the field names, types, nullability and related columns. Copy a name, follow a related table or open an editable question draft. The standard analysis workflow handles unsupported questions.
5. Choose **Review sample SQL** and inspect the validated projection. **Approve sample once** authorizes a single bounded run in its own session. The sample shows at most three rows and four eligible columns. Closing details discards the visible sample.

## Design and evidence

Stitch project `9538267694280435357`, screen `node_10090617691751652097`, supplied HTML and an empty screenshot object. The baseline is a browser rendering of the archived source at 1440 × 1024. The original archive includes CSS, tokens, configuration, asset information and one visual ERD state. [Source](../screens/schema-explorer/source.html) · [Metadata](../screens/schema-explorer/screen.json) · [Rendered reference](../screens/schema-explorer/reference.png) · [ERD state](../screens/schema-explorer/states/visual-erd.png)

The comparison uses equal-scale, unmasked captures. Stitch appears on the left. [Side by side](comparison.png) · [50% overlay](overlay.png) · [Absolute pixel difference](difference.png)

The shared shell has a 240-wide sidebar and 56-high header. The toolbar occupies 100 pixels at desktop size. The browser test measures a 912 × 868 canvas beside a 288-wide inspector. Iteration tightened header padding and node buttons, restored dot visibility and the dark pill action, corrected edge positioning after drag, and fitted the canvas to the available height on narrow screens. [Map](schema-map.png) · [Table view](schema-tree.png) · [Approved sample](schema-preview.png) · [375 × 812 mobile](schema-mobile.png)

The reference uses seven illustrative tables. The captured CSV pair has two tables, one approved inferred link and more empty canvas space. The app centers the graph automatically. Edge anchors follow the table sides. Dot positions move with the viewport. The inspector includes nullable status, copy controls, approval and version information. The source selector, avatar, disabled destinations, toolbar metrics, font rendering, icon shapes and React Flow attribution differ from Stitch. The sample replaces the illustrated values after explicit approval. SQL Studio remains unavailable. The screenshots document these differences for review.

## Metadata and safety

| Capability | Current behavior |
| --- | --- |
| Source | One active CSV collection per tab. DuckDB supplies relation names, inferred column types and nullability. The collection groups the file-backed tables. |
| Relationships | Only proposal IDs present in the approved catalog create edges. The inspector shows both matching columns and labels inferred links. Unapproved proposals create zero edges. |
| Unknown metadata | CSV exposes neither named database schemas nor a table/view distinction, declared primary or foreign keys, cardinality or total table row counts. The inspector labels unknown constraints. |
| Backend scope | PostgreSQL stores application metadata in configured environments. Business database adapters and switching among saved sources depend on future work. |
| Refresh | The workspace-scoped catalog read checks the active source under its mutation lock, re-introspects structural metadata and compares it against the approved version. Failure or drift replaces the diagram with recovery actions. |
| Samples | The preview endpoint creates a fixed read-only candidate through the reviewed-query service. Exact catalog identifiers are quoted. A user can approve one run and retrieve its limited result page. SQL edits are rejected for sample sessions. Fields marked sensitive are excluded. CSV ingestion currently initializes an empty sensitivity set, so the user must inspect the columns before approval. |

## Engineering changes

The repository had no existing ERD engine. `@xyflow/react` supplies the viewport, handles, accessible controls and draggable nodes. `@dagrejs/dagre` lays out connected tables. Disconnected tables use a compact grid. The explorer loads separately from the initial application bundle. Positions are local to the current map and reset on search, view change or refresh.

| Area | Files under the repository root |
| --- | --- |
| API and session logic | `apps/api/src/text_to_sql_api/{api/routes,application}/{csv_sources,reviewed_queries}.py` |
| API checks | `apps/api/tests/api/test_csv_sources.py`, `apps/api/tests/api/test_reviewed_query_routes.py` |
| Client and dependencies | `apps/web/package.json`, `apps/web/package-lock.json`, `apps/web/src/App.tsx`, `apps/web/src/api.ts` |
| Screen and integration | `apps/web/src/stitch/` contains SchemaExplorer.tsx, SchemaMap.tsx, TablePreview.tsx, schemaStyles.ts, WorkspaceShell.tsx, WorkspaceHome.tsx and DataSources.tsx |
| Design system | `apps/web/src/stitch/workspace.theme.ts` and regenerated `built/stitch-workspace.css` and `built/stitch-workspace.js` |
| Verification and documentation | `apps/web/e2e/query-workflow.spec.ts`, `IMPLEMENTATION_PLAN.md`, `docs/{architecture,product-spec,security-model}.md` and this directory |

## Verification

- API, domain, architecture, workflow and PostgreSQL contracts passed with 224 tests and 91.87% coverage. The evaluation smoke test passed. API tests cover workspace isolation, inactive and deleted sources, unknown relation input, fixed preview projections, revision rejection and execution before approval.
- All 17 Playwright tests passed. Real CSV tests cover single and multiple tables, approved and unapproved links, search, selection, dragging, panning, zoom, fit, automatic layout, expansion, copying, question drafting, preview approval and three returned rows. Regression coverage includes landing, onboarding, Data Sources, Workspace Home and analysis execution. Axe checks cover map, tree, mobile details and sample results.
- Intercepted responses exercise loading, failure, retry, empty and stale catalogs and 60-table search. These cases measure UI behavior. Actual CSV refresh and sample execution also ran against the development API at port 8000. Browser widths from 320 through 1440 showed zero horizontal page overflow.
- TypeScript, Vite, Ruff, mypy, Oxlint and the floor guard passed. Astryx reported 20 passes, three warnings and zero failures. Warnings cover theme packages, font loading and component styling. Oxlint reports generated declaration references and Vite flags large bundles. npm and pip audits found zero known dependency vulnerabilities. pip-audit skipped the unpublished local project package.
