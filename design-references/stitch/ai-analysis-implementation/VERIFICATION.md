# AI Analysis review

Local branch `archive/google-stitch-redesign`. Workspace Home and shell checkpoint `a2f934a`. Open the [workspace](http://127.0.0.1:5173/#ask), upload the demo sales CSV, approve its catalog, select the reviewed question, and approve the validated SQL to see the result.

## Design comparison

[Side by side](comparison.png) · [desktop](desktop.png) · [mobile](mobile.png) · [overlay](overlay.png) · [difference](difference.png). Both desktop images are 1440 × 1024. The left image is the rendered [Stitch HTML](../screens/ai-analysis/source.html) because Stitch returned no original screenshot. The right image uses the real sales fixture. The shell, question row, headline, split panels and composer follow the reference. The chart now places selectable category labels on its axis and values above the bars. Both result windows occupy the reference panel height on desktop. The desktop answer area reserves space for the two-line reference summary. In the demo capture, the split panels start within approximately four pixels of the reference. SQL wrapping follows the exact returned query. The reviewer can open processing details, source tables and columns, checks, raw rows, export and feedback.

## Functional verification

All twelve browser tests passed together on the final layout in 28 seconds, including keyboard chart selection and mobile and desktop accessibility checks. They exercise preparation, execution progress, real empty results, rejected SQL revisions, execution failure, unsupported questions, lost-response retry, manual approval, paging, feedback and joins. The golden journey verifies the three regional results from the sales CSV, the North headline, interactive West value, raw row and source disclosure. It checks overflow at five widths from 320 to 1440 and accessibility at mobile and desktop sizes. Landing and Workspace Home regressions passed. The build, lint, floor guard, three floor guard tests and architecture test passed. Astryx doctor reported zero failures and three warning categories covering theme/font verification and source styling. The build still reports a bundle size advisory.

## Implementation and limits

Changes cover App routing, WorkspaceShell, WorkspaceHome, AnalysisWorkspace, ResultChart, chart-data, QueryResultViews, workspace theme and generated files, browser tests, product specification and implementation plan. The floor checker gained a larger diff read buffer after the redesign exceeded Node's default buffer. Its rules and thresholds remain in force.

One active CSV collection supplies the real source. The headline describes a unique maximum across complete, untruncated grouped results. Ties and partial results use the execution summary. The backend exposes no generated narrative, contextual follow-ups, saved insights or time-series interpretation. Each composer submission is an independent query. The current design presents a bar/table switch, a factual observation, and a reviewed question suggestion. Release acceptance of these visible differences is pending.
