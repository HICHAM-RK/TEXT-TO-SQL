# Data Sources review · 6 December 2026

[Open Data Sources](http://127.0.0.1:5173/#sources) · [Comparison](comparison.png) · [Empty](sources-desktop.png) · [Active](sources-active.png) · [Mobile](sources-mobile.png) · [CSV upload](sources-upload.png) · [Provider availability](sources-provider.png)

## Design

Stitch returned desktop screen `node_7660509130156540445` and its 52,838-character HTML with an empty screenshot object. The [archived HTML rendering](../screens/data-sources/reference.png) and the desktop capture are both 1440 × 1054. The comparison places Stitch on the left. [Overlay](overlay.png) and [difference](difference.png) include all content. The four archived PostgreSQL states cover the [form](../screens/data-sources/states/connection-default.png), [testing](../screens/data-sources/states/connection-loading.png), [success](../screens/data-sources/states/connection-success.png) and [failure](../screens/data-sources/states/connection-error.png).

The shared sidebar, header, centered column, section headings and three-column provider grid use the workspace theme. Tablet and mobile use two and one columns. The real collection replaces three illustrative database rows, moving the grid upward. The CSV dialog keeps the working catalog controls. The availability preview uses inert labels and disabled database actions. Provider symbols, status text, button labels and the single-collection controls differ from the illustrative design.

## Capabilities and security

| Integration | Status | Behavior |
| --- | --- | --- |
| CSV with DuckDB | Implemented | Upload, infer tables and fields, add related files before approval, review relationships, activate, inspect, use and delete with confirmation. |
| Source persistence | Partial | Local files and optional PostgreSQL metadata storage. The UI holds one collection in memory. Reloading loses the selection because the API lacks a source list and detail read route. |
| PostgreSQL business data | Unsupported | Existing PostgreSQL repositories store application records. The provider preview accepts no credentials. |
| MySQL, Snowflake, BigQuery, Databricks, SQLite | Unsupported | Each card opens availability information. |

The four POST commands under /api/v1 are `/workspaces/{workspace_id}/sources/csv`, `/workspaces/{workspace_id}/sources/{source_id}/csv-files`, `/sources/{source_id}/catalog/review` and `/sources/{source_id}/deletion`. The service checks workspace ownership, validates uploads, requires explicit approval and audits deletion. The browser limits uploads to 100 MB. Active means the server approved the catalog. It provides no live database health guarantee. The CSV flow exposes upload and processing, failure and retry, successful review and confirmed deletion.

Database editing, connection testing and authentication failures require a workspace-scoped registry, list/read APIs, server-side secret references and rotation, read-only adapters with contract tests, bounded connectivity and schema checks, redacted error codes, versioned review, activation and audited disconnect. SQLite needs a controlled file import. Cloud warehouses need provider-specific identity and permissions. Credentials stay outside browser storage and logs.

## Files

App.tsx routes the screen. WorkspaceShell.tsx handles navigation and source status. DataSources.tsx owns connections, provider cards and dialogs. SourceOnboarding.tsx supports embedded review. query-workflow.spec.ts exercises the new flow. IMPLEMENTATION_PLAN.md and docs/product-spec.md describe its scope. The prior local checkpoint is 45aced7.

## Checks

All 13 browser tests passed in 32 seconds. Coverage includes the unavailable provider preview, simulated network loss followed by a real CSV retry, catalog approval and inspection, deletion cancellation and confirmation, source selection, mobile overflow, desktop and mobile accessibility scans, landing, Workspace Home and AI Analysis. The API, CSV application and architecture suites passed 21 tests. Production build, lint and floor guard passed. Astryx doctor recorded 20 passes, three warnings and zero failures. Generated declarations and bundle size still trigger advisories.
