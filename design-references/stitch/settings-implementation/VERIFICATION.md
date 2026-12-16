# Settings and workspace states

[Open Settings locally](http://localhost:5173/#settings). The branch is `archive/google-stitch-redesign`.

## Design and scope

The Stitch project contains eight approved screens, from Landing Page through Saved Insights. It has no separate Settings frame. Settings uses the shared workspace rail, editorial heading, surface tokens and a single scrolling preferences form. The existing library's grid and list presentations supply the browser-local preference. The theme is fixed to light. Credential entry and server policy changes stay outside the workspace UI.

The standalone Interactive Demo is deferred. Its two live-demo CTAs were removed from the landing page. The embedded [design reference](../screens/landing-page/states/interactive-demo.png) and interactive Answer, SQL and Results views remain available. No additional demo route, sample dataset or public AI endpoint was introduced.

## Screens and recovery

| Screen | Behavior verified or refined |
| --- | --- |
| Landing | Product, Features and example links reach their sections. Direct landing section links open the landing page. The demo tabs, copy action and primary workspace entry retain their behavior. |
| Workspace and onboarding | Reviewed CSV setup, upload progress, catalog confirmation, empty source, preparation, unsupported questions and retry use the existing workflow. Mobile rail links close navigation. Escape dismisses the menu and restores keyboard focus. |
| Data sources | CSV failures surface on the source form, catalog inspection requires a real upload, and deleting a source requires confirmation. External database providers show their availability and a CSV alternative. No external database connection test is simulated. |
| AI Analysis | Clarification, abstention, validation, execution, failed runs, empty results and returned rows have distinct states. A failed result download can reload rows without re-executing SQL. Truncation uses the actual result count. |
| Schema Explorer | Missing sources, loading, catalog drift, failed retrieval, retry, approved preview and large or empty catalogs are covered by the browser suite. |
| SQL Studio | Provider and generation failures offer local tools or retry. Rejected edits, empty results, execution failures, progress and bounded approvals use existing checks. |
| Query History and Saved Insights | Search, empty states, retrieval errors, retry, destructive confirmation and missing original sources use the existing session and artifact flows. Lazy workspace routes expose a loading status and skeleton. |
| Settings | Server values load independently of the local preference. An unreachable API shows a retry. The saved library preference survives a page reload. Changing the preference never changes server configuration. |

## Implementation inventory

- Backend: `api/routes/settings.py`, router registration and `tests/test_health.py`. The response projects five allowlisted values from the actual application configuration.
- Workspace: `App.tsx`, `WorkspaceNavigation.tsx`, `stitch/WorkspaceShell.tsx`, `stitch/Settings.tsx`, `stitch/libraryPreference.ts` and `stitch/insights/Insights.tsx`.
- Landing and results: `stitch/StitchLandingPage.tsx`, `stitch/LandingSections.tsx`, `stitch/Footer.tsx`, `QueryResultViews.tsx`, `QueryArtifactPanel.tsx`, `stitch/AnalysisWorkspace.tsx` and `api.ts`.
- Verification and contracts: `e2e/settings.spec.ts`, `e2e/query-workflow.spec.ts`, `e2e/insights.spec.ts`, product spec, architecture, security model, implementation plan and this report. No new dependencies.

## Verification

The full `make check` passed. The API and PostgreSQL contract suite passed 228 tests with 91.52% coverage, including architecture rules. The evaluation smoke test passed. All 25 Playwright tests passed, including the settings outage and retry, the persisted default in a populated library and result-row recovery after a network failure with exactly one execution. The Settings browser check covers keyboard navigation, active links, reload persistence, axe accessibility and widths of 320, 375, 768, 1024 and 1440px.

The floor guard, Ruff, mypy, frontend lint, production build, Astryx doctor and Markdown links passed. Existing lint and build warnings remain. npm and pip-audit found zero known vulnerabilities in audited dependencies. The local application package is unpublished and was excluded by pip-audit.

[Desktop settings](settings-desktop.png) · [Mobile settings](settings-mobile.png) · [Offline state](settings-offline.png)

The local app was opened against its development API and the SQL Studio shortcut was exercised. The final comprehensive application audit and standalone demo remain deferred.
