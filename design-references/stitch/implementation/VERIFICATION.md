# Landing-page implementation review — 2026-12-04

Scope: shared Stitch tokens/components and the landing page only. This is a local review deliverable, not a deployment or an assertion of pixel-identical parity. Other Stitch screens and backend capabilities are outside this phase.

## Source and provenance

- Stitch project: `9538267694280435357`; landing screen: `node_417472017853162961`.
- Source metadata specifies a 1440 × 3629 desktop viewport. Stitch returned an empty screenshot object; an original screenshot could not be downloaded.
- Archived HTML, extracted CSS, token configuration, SVG inventory and reference rendering are in `../screens/landing-page/`. The reference PNG is a local rendering of that Stitch HTML, not an original Stitch screenshot.
- The reference contains seven inline SVGs and Lucide icons, with no standalone raster image assets. These source graphics and icons informed the implementation; the former landing page was not used as the visual reference.
- `landing-original-viewport.png` was captured from the running app with a 1440 × 3629 viewport after fonts loaded. Full document height is 3695px; the archived reference is 3675px tall. A full-page screenshot may exceed its viewport height.
- `comparison.png` places reference on the left and implementation on the right. `overlay.png` and `difference.png` compare their full-size pixels with white padding for differing document heights, without masks or tolerance thresholds. These artifacts expose differences; they are not automatic passing baselines.

## Design and section review

| Area | Implemented and inspected | Remaining difference |
|---|---|---|
| Tokens | Central typography, palette, gradients/grain, dimensions, spacing, borders, shadows and radii extracted from Stitch; landing-scoped Astryx theme | Component internals retain some Astryx structure |
| Fonts | Browser confirmed loaded Newsreader, Geist and Geist Mono | Font service availability remains an external dependency |
| Navigation and hero | Centered headline, italic second line, two CTAs, atmosphere, three rotated floating cards, source SVG chart | Minor icon/control treatment and preview density differ |
| Product preview | 896px window, sidebar, prompt, answer, monthly chart, source/status and composer | Illustrative only; not a new working workspace |
| Positioning and sources | Source marks, typography and centered composition | Integrations are illustrative, not working connectors |
| Capability cards | Three pastel cards, icons, query prompt, seven chart bars and highlighted SQL | Astryx code gutter and card heights differ slightly |
| Interactive demo | Step controls, Answer/SQL/Results switching, code and product chart, takeaway | Tables/control decoration differ; source percentage wording retained in illustration |
| How it works | Correct three-step order, 16px/22px titles, side-by-side icon/text, desktop arrows, mobile stack | Responsive layout is derived from source breakpoints |
| Trust | Three columns on desktop, stacked below 1024px, three pillars, SQL window dots/copy/footer | SQL is formatted as six lines for readability instead of five; copied SQL remains the source query |
| Final CTA | Source headline, two CTAs, grain/gradient and generous padding | Small accumulated vertical-position difference |
| Footer | Brand, product/resources and working repository/documentation links | Company/About/Blog/Contact/Pricing destinations are omitted because none exist; an illustrative-scope disclaimer is added |

The footer omission and preview disclaimer are explicit product-scope differences requiring review before release. No claim is made that the unsupported integrations, chart generation, or general AI workflow are implemented. The original source itself uses placeholder destinations and illustrative figures. This review does not certify those marketing claims.

## Functional and responsive evidence

- Full Playwright suite: **8 passed**, 20.8 seconds. Includes golden CSV workflow, validation/approval/edit boundaries, feedback, unsupported-question abstention, unapproved/approved joins, idempotent retry, bounded paging, missing-file failure and landing/onboarding.
- Landing check covers 320, 375, 768, 1024, 1133 and 1440px widths. Both reported sections have three semantic subheadings and no overflowing descendants. Global overflow remains within the existing one-pixel tolerance.
- SQL/Results/Answer switching, clipboard content, CTA to `#ask`, and axe accessibility checks pass.
- Desktop and mobile section screenshots were visually inspected: `sections-1133.png`, `how-it-works-375.png`, `trust-375.png`.
- Forced-colors and reduced-motion browser emulation at 720px reports zero horizontal overflow; keyboard Tab reaches Get started. Transparent chart outlines become black in forced-colors mode so bars remain visible when fills are suppressed. Screenshot: `accessibility-forced-colors.png`. This is a supplementary check, not a comprehensive assistive-technology certification or a native 200% browser-zoom test.
- Original-viewport comparison confirms the section order, centered composition, palette, typography and major illustration geometry closely follow Stitch. Exact pixel parity is not claimed.

## Engineering checks

- TypeScript and Vite production build pass.
- Oxlint: no errors; three generated triple-slash declaration warnings remain.
- Astryx doctor: 20 pass, 3 warnings, zero failures. Advisories concern font loading and styling/icon practices; browser font loading was independently checked.
- npm dependency audit: zero vulnerabilities.
- Constraint floor guard: clean. `git diff --check`: clean.
- Backend architecture dependency test: one passed.
- Byte comparison against the pre-redesign checkpoint: **134 backend/existing frontend files unchanged**, excluding the intentional App landing import and new Stitch directory. macOS archive metadata entries were excluded. Existing user changes were preserved.
- No backend code was changed. The Docker-dependent full `make check` was not rerun for this frontend-only phase; this report does not claim that broader gate passed.
- Existing large-bundle warning remains: main chunk approximately 1.31 MB raw / 406 KB gzip.

## Modified files for this phase

- `apps/web/src/stitch/`: reusable components, extracted tokens, theme and generated theme outputs, landing composition, hero illustrations, product preview, sample charts, interactive demo, how-it-works/trust/CTA sections, SQL window, source marks and footer.
- `apps/web/src/App.tsx`: routes the existing landing branch to the Stitch page; journey/backend state wiring retained.
- `apps/web/package.json` and `package-lock.json`: Lucide icon dependency.
- `apps/web/e2e/query-workflow.spec.ts`: reference-fixture assertions, landing navigation/clipboard/overflow checks and reliable wait for the second CSV upload form.
- `IMPLEMENTATION_PLAN.md`: scoped progress and review status.
- `design-references/stitch/`: retrieved source material, extracted design artifacts and verification images/report.

No commit, push or deployment was made for this phase. Internal-screen migration must wait for the user's review.
