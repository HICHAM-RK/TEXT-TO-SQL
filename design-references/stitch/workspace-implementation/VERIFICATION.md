# Workspace Home and shared shell review

Date: 2026-12-04. Branch: `archive/google-stitch-redesign`. Landing checkpoint: `718882f`. No push or merge.

## Reference

Stitch screen `projects/9538267694280435357/screens/node_11798703661656408530`, retrieved through MCP with its generated HTML. Original screenshot is unavailable: the API returns `{}`. The archived source HTML, CSS, token configuration and SVG/Lucide inventory in `../screens/workspace-home/` are the visual source. Its local reference rendering is 1440 × 1024; it is not an original Stitch screenshot.

## Delivered components and behavior

- `WorkspaceShell.tsx`: reusable sidebar, brand, New analysis action, navigation, top bar, source control, catalog status and local identity. Compact screens use a navigation toggle.
- `WorkspaceHome.tsx`: centered editorial heading, labelled multiline input, Ask action, three source-defined suggestion cards, errors and relationship warning. Suggestions fill and focus the real input. Submission invokes `journey.askQuestion`; no mock answers or new backend execution paths.
- `SourceSelector.tsx`: shared accessible source control, showing the actual approved CSV collection in both locations.
- `workspace.theme.ts` and generated `built/stitch-workspace.*`: isolated workspace theme derived from the shared Stitch system, with reference dimensions, typography, colors and button styling.
- `App.tsx`: mounts the new shell/home only for an active source with no query on `#ask`. New analysis clears the draft. Existing onboarding, source management and analysis presentation remain in their current routes. Analysis redesign was not started.

## Visual evidence

`workspace-home-1440.png` uses the exact 1440 × 1024 reference viewport. Other captures cover 1024, 768, 375 and 320px widths. `comparison.png` places Stitch on the left and implementation on the right. `overlay.png` and `difference.png` retain unmasked pixel differences.

The inspected composition retains the 240px sidebar, 56px header, 768px main content width, Newsreader headline, Geist UI text, three pastel cards and the reference section order. Mobile stacks the cards and exposes navigation through a toggle. Desktop and mobile screenshots were inspected; automated accessibility checks pass at all five widths.

Remaining differences:

- Source text is the uploaded filename, not the fictional Sales/PostgreSQL connection. The status says Catalog approved, not a live database-health claim.
- Schema explorer, SQL Studio, history, saved insights and Settings are visibly unavailable. They have no existing implemented routes; this phase does not build those screens. The local identity avatar is informational, not an account menu or new authentication system.
- The backend currently owns one active CSV collection. Both selectors open and select that collection; multiple-database switching is not implemented. PostgreSQL/Snowflake/BigQuery are not fabricated as connected options.
- The supported reviewed-question shortcut remains below the main composition. Unsupported suggested questions use the existing abstention path.
- Ask is disabled for an empty question; the source reference displays an enabled black button. Some Astryx selector, avatar, input-resize and button details differ, as do small spacing offsets. Exact pixel parity is not claimed.

## Verification

- Nine Playwright tests passed (23.5 seconds): original CSV workflow, approval/revision/execution boundaries, feedback, abstention, joins, retry, paging, missing-file handling, landing/onboarding and new Workspace Home checks.
- Workspace-specific coverage includes suggestion text, draft reset, both source selectors, five widths, axe accessibility, overflow and mobile navigation to Data sources.
- TypeScript/Vite production build and lint pass. Generated declaration warnings and the existing large-bundle warning remain.
- Astryx doctor: 20 pass, 3 warnings, zero failures. Font-service and styling advisories remain.
- `make floor` and `git diff --check` pass. The old duplicate-heading assertion became a same-named textbox assertion. An exact owned exception expires 2026-12-18; three isolated guard tests verify that it requires the replacement and rejects unrelated removals. Remove it once the migration enters the comparison baseline.
- No backend source changes relative to the landing checkpoint. Landing source and landing theme are unchanged; landing regression tests pass. Existing unrelated dirty frontend files were preserved.
- Full Docker-dependent `make check` was not run for this frontend phase; no claim is made that it passed.

## Modified files for this phase

New: the four workspace source/theme files and generated theme outputs listed above; `scripts/floor-guard.test.mjs`; this evidence directory.

Changed: `apps/web/src/App.tsx`, `apps/web/e2e/query-workflow.spec.ts`, `IMPLEMENTATION_PLAN.md`, `CONSTRAINTS.md`, `scripts/floor-guard.mjs`.

Local review: start at `http://127.0.0.1:5173/#ask`, upload the existing demo CSV and approve its catalog to enter Workspace Home. The API is running on port 8000. No user-data fixture was silently installed into the development workspace.

Stop at this phase for user review. Other internal-screen redesigns remain deferred.

## Checkpoint review — 2026-12-05

The user authorized the next AI Analysis phase. The Workspace Home report was reviewed before checkpointing. The floor exception remains necessary because the checker compares with `origin/main`, which still contains the legacy heading assertion; a local checkpoint does not change that comparison baseline. Its owner, exact replacement requirement and 2026-12-18 expiry remain documented in `CONSTRAINTS.md`. The floor guard and all three exception regression tests pass at this review. No push or merge is authorized.
