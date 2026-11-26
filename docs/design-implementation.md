# Editorial redesign

Visual authority: [DESIGN.md](../DESIGN.md), supplied by the user. Product behavior remains owned by the product, architecture and security specifications.

## Audit

- React 19 / TypeScript / Vite; Astryx neutral theme, Heroicons. No router or authentication flow exists.
- The entry point forces dark mode. Typography is Figtree. No public landing page exists.
- App.tsx owns the shell; useCsvJourney owns API-backed state. api.ts is the unchanged transport boundary.
- SourceOnboarding supports first CSV upload, additional files, catalog inspection and explicit relationship selection. QueryArtifactPanel supports SQL inspection, evidence, exact approval, execution and export.
- Sidebar hash links currently imply history, semantic editing, evaluation and settings routes that are not implemented. The conversation composer has an empty submit handler.
- Supported server operations: CSV upload/add/review/delete, reviewed query creation/get/approval/execution/export. Only the two reviewed revenue questions are supported. PostgreSQL, general AI generation, charting, saved insights and persistent history are not yet exposed.
- Existing responsive behavior swaps conversation/review panes below 1200px. Tables and identifiers require narrow-screen verification.

## Compatible adaptations

- Keep Astryx primitives and Heroicons. Map the supplied tokens through a local Astryx theme rather than a second CSS framework or shadcn.
- Keep QueryProof, the existing UI name.
- Expose only working routes and actions. Marketing examples are explicitly illustrative; production results always come from the API.
- Omit charts and metrics because the current contract has no semantic visualization metadata. Keep the real results table and preserve precision.
- Preserve read-only approval, abstention and consumed-approval behavior. No editable SQL or free-form composer until supported.
- Use a static gradient rather than persistent decorative motion.

## Roadmap

- [x] Audit stack, routes, components and backend capabilities.
- [x] Foundations: centralized palette, typography, spacing, focus and light mode.
- [x] Primitives: use existing accessible Astryx primitives with shared theme variants.
- [x] Analytics: reusable honest results, SQL and evidence views.
- [x] Marketing: editorial landing with valid navigation and illustrative product preview.
- [x] Application: calm analysis and source review with working navigation.
- [x] Polish: responsive hierarchy, copy, keyboard, contrast and motion.
- [x] QA: full repository gate, screenshots and real approved/abstained CSV journeys.

## Verification record

- `make check` passes: the constraint floor, Ruff, formatting, mypy, 85 backend tests, 91.42% coverage, evaluation smoke test, frontend lint/build, Astryx doctor, Markdown links and Python/npm dependency audits.
- Browser screenshots were inspected at 320, 375, 768, 1024 and 1440 CSS pixels. The document did not overflow at any required width; narrow metadata becomes one column and the desktop analysis rail remains 360 pixels.
- The approved journey passed with `orders.csv` and `customers.csv`: relationship review, reviewed SQL, one-time approval/execution, provenance, safe CSV export and exact `Enterprise 150` / `SMB 100` results.
- The no-relationship journey visibly abstained: no SQL was generated or executed, and the UI directed the user back to source review.
- The skip link showed the configured focus outline, loaded display/body fonts were confirmed through the browser font API, and the tested pages emitted no console errors or warnings.
- Non-failing generated-tool warnings remain: Astryx cannot statically prove externally loaded font files, generated theme imports are reported as stylesheet use, generated declaration files use triple-slash references, and Vite reports the current application bundle above its advisory 500 kB chunk threshold.
