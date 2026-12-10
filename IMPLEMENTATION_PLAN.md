# Stitch UI Implementation Plan

## Settings and workspace states — 2026-12-10

Settings is available at `/#settings` on the Google Stitch redesign branch. It exposes
the effective server configuration and a browser preference for the existing insight
library layouts. See the [phase verification report](design-references/stitch/settings-implementation/VERIFICATION.md).

**Deferred to a future release:** the standalone Interactive Demo. Its [approved embedded
reference](design-references/stitch/screens/landing-page/states/interactive-demo.png) and the
[landing design source](design-references/stitch/screens/landing-page/source.html) remain archived.
The landing page keeps its embedded Answer, SQL and Results example. Standalone demo CTAs
are hidden. A separate route, sample dataset and public AI endpoint are deferred. The final
comprehensive application audit is a later phase.

## Saved Insights — local implementation, 2026-12-09

Query History checkpoint `4e8736b` precedes this phase. The library and detail routes are
`/#insights` and `/#insights/:id`. See the [Saved Insights verification report](design-references/stitch/insights-implementation/VERIFICATION.md)
for persistence boundaries, browser workflows, visual comparisons and release limitations.

## Query History — local implementation, 2026-12-09

SQL Studio checkpoint `8d34d1b` precedes this phase. The shared workspace opens
history at `/#history`. Both repositories expose a workspace-scoped view of
reviewed sessions with filters, cursor pagination, historical detail and confirmed
list removal. Reopening verifies the original CSV collection and catalog. Reruns
create a fresh candidate requiring explicit approval. See the [verification report](design-references/stitch/history-implementation/VERIFICATION.md)
for reference comparisons, tests and persistence boundaries.

## SQL Studio — local implementation, 2026-12-09

Schema Explorer checkpoint `2da0c22` precedes the Studio work on `codex/google-stitch-redesign`.
Open `/#sql` from the workspace with an approved CSV source or import a candidate
from AI Analysis. See the [SQL Studio verification report](design-references/stitch/sql-studio-implementation/VERIFICATION.md)
for backend coverage, editor behavior, visual comparisons and limitations.

## Schema Explorer — local implementation, 2026-12-06

Data Sources checkpoint `c6b0ec2` on `codex/google-stitch-redesign`. Open `#schema` from
the workspace or an approved CSV collection. The catalog endpoint verifies live metadata.
The map and table view share a searchable inspector. A separate preview session validates
a fixed query and requires approval for a single run. CSV relationships retain their
inferred origin and review status. Relational keys and cardinality require an adapter that
provides them. The [verification report](design-references/stitch/schema-implementation/VERIFICATION.md)
records the implementation, tests, comparisons and remaining design differences.

## Data Sources — local implementation, 2026-12-06

The AI Analysis checkpoint is `45aced7` on `codex/google-stitch-redesign`. The [Data Sources report](design-references/stitch/data-sources-implementation/VERIFICATION.md) records the live CSV flow, connector assessment, screenshots and verification. The current entry is `/#sources`. Full source discovery across reloads and database connections depend on new server APIs. The PostgreSQL availability dialog shows the configuration layout as read-only labels. Only CSV accepts input.

## Previous phase: AI Analysis — 2026-12-05

Authorized by the objective attachment `goal-objective.md` read in full on 2026-12-05. Scope is AI Analysis and existing workflow integration only; subsequent source/schema/SQL Studio pages remain excluded.

- [x] Verify `codex/google-stitch-redesign`; review previous report and checkpoint Workspace Home/shell locally as `a2f934a`. No push or merge.
- [x] Review floor exception: still needed against `origin/main`, owned and expiring 2026-12-18; guard and three regression tests pass.
- [x] Retrieve AI Analysis metadata and HTML from Stitch MCP, screen `node_14354214249711675996`, viewport 1440 × 1024. Screenshot response is empty; render the generated HTML as explicitly authorized.
- [x] Audit current response/progress/result contracts and map each visual component to real data, with unsupported functions identified.
- [x] Implement shared-shell analysis layout with immediately visible SQL, real progress/answer/results, safe controls and persistent composer.
- [x] Verify success, validation/execution failure, empty results, unsupported questions and connection errors; preserve explicit approval and edit invalidation.
- [x] Compare reference and implementation at matching viewport and responsive widths, then run relevant functional/accessibility/regression gates.
- [x] Deliver report with screenshots, modified files, limitations and local URL; stop for review.

Reference structure: original question/status and expandable processing details; editorial answer; 5/11 SQL and 6/11 visualization split; sage insight panel; actions/source disclosure; follow-up suggestions and persistent composer. The original source includes chart and table modes and unsupported actions that must be checked against actual backend capabilities before integration.

Local verification and comparison are available in the [AI Analysis report](design-references/stitch/ai-analysis-implementation/VERIFICATION.md). Visual acceptance of the documented differences remains open.

## Active phase: shared application shell and Workspace Home — 2026-12-04

Current delivery status: implemented locally for review. See [Workspace Home verification](design-references/stitch/workspace-implementation/VERIFICATION.md) for screenshots, comparison, modified files and functional limitations. The historical progress notes below retain their original chronology. No further screen redesign is authorized by this phase.

- [x] Verify dedicated branch `codex/google-stitch-redesign`.
- [x] Create local landing/design-system checkpoint `718882f`. No push or merge. Existing internal-screen edits remain unstaged.
- [x] Retrieve Workspace Home metadata and generated HTML through Stitch MCP: `projects/9538267694280435357/screens/node_11798703661656408530` (1440 × 1024). Screenshot remains unavailable (`{}`); archived HTML rendering is explicitly a substitute reference, not an original screenshot.
- [x] Inspect archived CSS/token configuration and asset inventory: one inline brand SVG, Lucide icons, no raster image assets.
- [x] Implement shared shell and Workspace Home, binding submission to `journey.askQuestion`; retain authoritative source and session state.
  - Initial components now exist in `WorkspaceShell.tsx` and `WorkspaceHome.tsx`; the active-source, no-query `#ask` branch uses `journey.askQuestion`. Production build passes. Visual fidelity, selector behavior, mobile navigation and regression updates remain in progress.
  - Verification update: all nine browser tests pass, including the five-width Workspace Home accessibility/overflow check, source-selector opening/selection, draft reset and mobile Data sources navigation. Build/lint pass and Astryx doctor reports zero failures. The floor guard flags replacement of the legacy heading assertion with the visible textbox assertion; this finding remains unresolved and the phase is not yet complete.
  - Floor finding resolved through an exact, owned, expiring role-migration exception in `CONSTRAINTS.md`. Three isolated guard tests verify acceptance of the documented replacement and rejection of missing replacement/unrelated assertion removal. `make floor` passes. Current screenshots are saved in `design-references/stitch/workspace-implementation/`; final visual review/report remains outstanding.
- [x] Verify desktop/reference and responsive screenshots, source selection, navigation, submission, accessibility and landing regressions.
- [x] Record final files, comparisons, checks and limitations; stop before AI Analysis redesign.

Reference measurement checklist: 240px sidebar; 56px header; 768px maximum composer/content column; centered main content with 64px vertical padding; 40px New analysis/Ask buttons; 32px top-bar controls; three suggestion columns with 16px gaps and 24px card padding. Confirm rendered dimensions during implementation.

Functional boundary: only `#home`, `#ask`, and `#sources` currently route, with one active CSV collection. No account/authentication flow or PostgreSQL/Snowflake/BigQuery source registry exists. The shell must not fabricate these capabilities. Suggestions may populate actual questions and use the existing server's clarification/abstention behavior. Preserve existing source deletion, reset, loading/error handling and approval workflow.

Status: shared design system and landing-page implementation are available locally for review (2026-12-04). The user authorized this scoped phase; internal application screens remain outside it. Visual deviations listed in the verification report are not release-approved. All subsequent phases remain unstarted.

Current phase evidence: [landing verification report](design-references/stitch/implementation/VERIFICATION.md). Earlier checkpoint notes below describe their status at the time, not the current landing implementation.

## Strict Stitch fidelity contract — controlling requirements

These requirements supersede any permissive interpretation of reuse, omission, substitution, or phased delivery elsewhere in this document. Google Stitch is the visual acceptance target for all eight screens and their embedded states. Existing frontend markup and component defaults have no authority over the approved appearance.

- Reproduce the approved composition, section order, column proportions, content widths, spacing, typography, line heights, icon treatment, colors, gradients, borders, shadows, radii, chart geometry, and control placement. “Inspired by”, approximate editorial styling, and default component styling are not acceptance criteria.
- Preserve the approved interface while replacing its implementation as needed. Reuse a visual component only when its rendered output matches the reference; otherwise rebuild its presentation using the permitted component/theme system.
- Do not remove a designed panel, chart, card, navigation item, or state merely because its backend is missing. Track the dependency and keep that screen incomplete. A clearly labeled fixture preview may demonstrate visual fidelity, but cannot count as a functioning production screen.
- Unsupported integration claims, safety omissions, and conflicts with existing product scope require an explicit decision before releasing the affected screen. Do not silently rewrite the approved design, substitute tables for designed charts, or claim a deferred screen is complete. Proposed disabled states or copy changes must be presented for approval.
- Preserve deterministic validation, explicit approval, evidence, uncertainty, and execution bounds. If the approved frame does not accommodate a required control, document the specific conflict and obtain approval for the smallest necessary adjustment.
- Match supplied desktop dimensions exactly for comparison. Where no approved mobile/tablet design exists, derive responsive behavior from the same hierarchy and document it as an adaptation requiring review; do not claim pixel parity with an unavailable reference.
- Before implementation, produce a per-screen measurement checklist from archived HTML/CSS and reference images. During QA, capture the same viewport, fonts, fixture data, zoom, and state. Review side-by-side images, an overlay, and a difference image. Any intentional difference must have a written reason and user approval. No unexplained visible geometry, typography, content, or styling mismatch may pass.
- Font rasterization differences may be isolated in comparison tooling only when demonstrated to be environmental. Do not hide layout errors behind broad masks or an aggregate pixel tolerance. Functional tests and visual fidelity are independent release gates.

## Preparation checkpoint and approval gate

Preparation completed on 2026-12-03:

- Reviewed Git status: 18 modified tracked frontend/test/theme files plus untracked planning, handoff, skill-output, and design-reference files. These existing changes were retained.
- Original branch: `codex/multicsv-e2e-proof`; baseline HEAD: `2a7ecea6b32f1831473b843af60b6895865159d3`.
- Recovery ref: `codex/checkpoint-pre-stitch-20261203` points to that HEAD. The ref alone does not contain uncommitted changes.
- Complete tracked/non-ignored working-file snapshot: `.git/stitch-checkpoints/pre-redesign-20261203/worktree.tar.gz` (390 entries), SHA-256 `4995103b133ea0a92041ea97b534e5db2c4acf237f7064e6b098e6990cd77ceb`. This includes the uncommitted application and planning/design files before this revision. Ignored dependencies, uploads, credentials, and runtime databases are deliberately outside this source checkpoint and remain untouched.
- Dedicated current branch: `codex/google-stitch-redesign`. No application files were edited during this preparation.
- Recovery procedure: create a separate checkout at the recovery ref, verify the archive checksum, and extract the archive there. Compare before copying anything back; do not reset or overwrite the active worktree. The Git index in the original checkout remains unchanged.
- All eight screen HTML sources, eight local full-resolution reference renderings, 15 embedded-state PNGs, and the design-system document are accessible in `design-references/stitch/`. The archive checksum manifest verifies 86 files. PNGs are local renders of the retrieved HTML; Stitch supplied no original screenshots or explicit approval metadata. The user-designated archive is the frozen review baseline.

The subsequent user instruction authorized implementation of the shared design system and landing page only. This authorization does not approve future visual deviations, unsupported product claims, or implementation of the remaining screens.

## Frontend replacement and functional preservation map

| Existing file / surface | Presentation to replace | Functional logic to preserve |
|---|---|---|
| `App.tsx` | Current shell, panel arrangement, ad-hoc route presentation | Session/source state wiring, workflow status, announcements, deletion/reset commands; migrate routing with compatibility |
| `LandingPage.tsx` | Current page composition and illustrations, wherever they differ from Stitch | Working navigation and demo interactions; keep fixtures clearly illustrative |
| `WorkspaceNavigation.tsx` | Sidebar, header, workflow display presentation | Route destinations, active state, workflow status and compact navigation behavior |
| `QuestionComposer.tsx` | Composer layout, example treatment, spacing | Input validation, submission, busy/error state, supported-question/abstention semantics |
| `QueryConversation.tsx` | Message and answer layout | Authoritative question, answer, uncertainty and session artifacts |
| `QueryArtifactPanel.tsx` | Tab/panel arrangement and SQL surface | Tab state, revision submission, validation/approval/execution bindings |
| `QueryResultViews.tsx` | Table/progress presentation to match approved frames | Bounded paging, result availability, export, progress and errors; charts require their own contract |
| `QueryTrustControls.tsx` | Control layout and evidence/validation presentation | Exact-candidate approval, edit invalidation, execute gating, feedback and pending states |
| `SourceOnboarding.tsx` | Upload/review layout within Stitch Data Sources | Upload/add-file/review/activate/delete commands and explicit relationship approval |
| Editorial theme source and generated outputs | Tokens/component styling that conflict with measured Stitch values | Centralized Astryx theme architecture, accessible focus and reduced-motion behavior |
| `useCsvJourney.ts`, `api.ts` | No visual replacement | Typed API contracts, idempotency, async state, SSE, revision, approval, execution, feedback; refactor only with behavioral coverage |
| Backend domain/application/adapters and tests | No redesign-driven replacement | Existing contracts, safety, persistence, audit, recovery, bounded execution, CSV workflows |

New Schema Explorer, SQL Studio, History, and Saved Insights presentations must be built from their approved screens. Existing reusable logic is an integration asset; retaining an incompatible layout is not a reuse requirement.

Last audited: 2026-12-03

## Authority and scope

This plan maps the approved Google Stitch project to the application that exists in this repository.

- **Visual source of truth:** the eight archived Stitch screens and their state captures in [`design-references/stitch/`](design-references/stitch/).
- **Functional source of truth:** the current repository, especially [`docs/product-spec.md`](docs/product-spec.md), [`docs/architecture.md`](docs/architecture.md), [`docs/security-model.md`](docs/security-model.md), and the executable API and web code.
- **Safety floor:** [`CONSTRAINTS.md`](CONSTRAINTS.md), the repository `AGENTS.md`, and [`apps/web/AGENTS.md`](apps/web/AGENTS.md).
- **Existing technical sequence:** [`docs/implementation-plan.md`](docs/implementation-plan.md). This root plan adds the Stitch-to-product implementation delta; it does not replace the staged technical plan.

The Stitch screens define appearance, hierarchy, density, navigation, and intended UI states. They do **not** prove that an integration, API, or workflow exists. A control must remain absent or explicitly unavailable until its owning backend capability is implemented and tested.

The following runtime invariant is unchanged:

> Understand → Retrieve → Plan → Validate → Explain → Await approval → Execute

RAG supplies evidence only. Model output never grants execution authority. Ambiguous or unsupported questions clarify or abstain. SQL edits invalidate validation and approval. Only validated read-only SQL may be approved and executed through bounded source adapters.

## Status vocabulary

| Label | Meaning |
|---|---|
| **Implemented** | Wired into the current application and covered by current tests. |
| **Latent** | A tested module or interface exists, but it is not composed into the live API/UI path. |
| **Missing** | No complete domain-to-UI capability exists. New implementation is required. |
| **Visual only** | Present in Stitch as a design target; it must not be presented as working functionality yet. |

---

## 1. Current application architecture

### 1.1 System shape

```text
React 19 + Astryx + Vite
  └─ typed API client / useCsvJourney
       └─ FastAPI routes
            ├─ CsvSourceService
            │    ├─ LocalCsvFileStore
            │    └─ CsvDuckDBAdapter
            ├─ ReviewedQueryService (current live query path)
            │    ├─ SQLGlotValidatorFactory
            │    ├─ approval + command/execution claims
            │    ├─ bounded DuckDB execution
            │    ├─ progress/audit/query repositories
            │    └─ process-local ResultStore
            └─ FeedbackService

Latent, not composed into the current live path:
  StrandsWorkflowOrchestrator → WorkflowService
    ├─ ModelProvider / Strands Bedrock adapter
    ├─ RetrievalStore / hybrid retrieval adapters
    ├─ semantic registry and indexers
    └─ CandidateValidator
```

The backend follows ports-and-adapters boundaries. Domain and application contracts are independent of FastAPI, Strands, SQLGlot, DuckDB, PostgreSQL, and provider SDKs. This separation is reusable and must be preserved.

### 1.2 Frontend architecture

Current stack:

- React 19, TypeScript, Vite 8.
- Astryx 0.7.16 for layout, controls, tables, dialogs, navigation, and theme integration.
- Heroicons for icons.
- A custom editorial theme using Newsreader headings, Geist UI text, warm off-white surfaces, pastel accents, and shared design tokens.
- No routing library, global store, server-state library, chart library, SQL editor, or graph/ERD library.

Current route handling is a `window.location.hash` listener in [`apps/web/src/App.tsx`](apps/web/src/App.tsx):

- `#home` → landing page.
- `#ask` → source onboarding, question composer, or active analysis depending on journey state.
- `#sources` → current CSV source onboarding/review.

Current state is owned by [`apps/web/src/useCsvJourney.ts`](apps/web/src/useCsvJourney.ts). It coordinates one hard-coded local workspace and one active CSV journey. It is suitable for the existing linear flow but not for eight independently addressable screens, list/detail views, filters, or durable navigation state.

Existing reusable frontend modules:

- `LandingPage` — marketing/illustrative page.
- `SourceOnboarding` — CSV upload, multi-file additions, catalog review, relationship approval, activation, deletion.
- `QuestionComposer` — honest supported-question entry and abstention handling.
- `QueryConversation` — question/answer narrative.
- `QueryArtifactPanel` — SQL/results/evidence review surface.
- `QueryResultViews` — bounded result table, progress, paging, export.
- `QueryTrustControls` — validation, approval, execution, feedback, and revision controls.
- `WorkspaceNavigation` — current product shell and workflow summary.
- `api.ts` — typed client for all currently exposed endpoints.

### 1.3 Backend architecture and APIs

The live FastAPI composition root is [`apps/api/src/text_to_sql_api/api/main.py`](apps/api/src/text_to_sql_api/api/main.py).

Current production/runtime characteristics:

- Local development may use in-memory metadata repositories.
- Production requires `TEXT_TO_SQL_APP_DATABASE_DSN` and refuses volatile metadata storage.
- That PostgreSQL database stores **application metadata**. It is not a user-connected PostgreSQL business source.
- CSV files are persisted through a workspace-scoped file store and queried through in-memory DuckDB connections.
- Complete result rows are process-local and ephemeral; durable sessions retain only safe schema/summary metadata.
- The live query service is `ReviewedQueryService`, not the general Strands workflow.

Current exposed API capability:

| Capability | Current route(s) | Status |
|---|---|---|
| Health | `GET /health` | Implemented |
| Upload first CSV | `POST /workspaces/{workspace_id}/sources/csv` | Implemented |
| Add CSV to collection | `POST /workspaces/{workspace_id}/sources/{source_id}/csv-files` | Implemented |
| Review/activate catalog relationships | `POST /sources/{source_id}/catalog/review` | Implemented |
| Delete CSV source | `POST /sources/{source_id}/deletion` | Implemented |
| Start reviewed query | `POST /query-sessions` | Implemented |
| Revise SQL candidate | `POST /query-sessions/{id}/sql-candidates` | Implemented |
| Approve candidate | `POST /query-sessions/{id}/approvals` | Implemented |
| Execute approved candidate | `POST /query-sessions/{id}/executions` | Implemented |
| Read one query session | `GET /query-sessions/{id}` | Implemented |
| Stream workflow progress | `GET /query-sessions/{id}/events` | Implemented |
| Read a result page | `GET /query-sessions/{id}/results` | Implemented while process-local rows exist |
| Export bounded result | `GET /query-sessions/{id}/export.csv` | Implemented while process-local rows exist |
| Submit feedback | `POST /query-sessions/{id}/feedback` | Implemented |
| Read review candidates | `GET /workspaces/{id}/review-candidates` | Implemented, not exposed in current product UI |

Missing API surfaces include source listing, generic database connection lifecycle, schema browsing, query-session listing/search/deletion, saved-insight CRUD, and visualization descriptors.

### 1.4 AI agents and SQL generation workflow

#### Live path — implemented but intentionally narrow

`ReviewedQueryService` currently supports a controlled reviewed-query experience. It recognizes two reviewed revenue questions and abstains otherwise. The live UI must not imply open-ended AI generation until the general workflow is composed.

The live path already preserves critical behavior:

1. Bind the question to the active source and immutable catalog.
2. Produce a reviewed SQL candidate for supported questions or abstain.
3. Validate deterministically with SQLGlot and catalog policy.
4. Explain the candidate and expose evidence/validation.
5. Require explicit approval bound to the exact candidate revision and versions.
6. Execute once through bounded DuckDB credentials/context.
7. Page/export the ephemeral result and retain a privacy-shaped summary.

#### General AI path — latent

The repository includes:

- `WorkflowService` with typed workflow snapshots.
- `StrandsWorkflowOrchestrator` with understand, retrieve/plan, generate, validate, and explain nodes.
- `StrandsBedrockModelProvider` with typed outputs and bounded provider calls.
- `TitanEmbeddingProvider`.
- deterministic, in-memory, and PostgreSQL retrieval adapters.
- semantic registry/indexing modules and semantic YAML artifacts.

These modules are not wired into `create_app()` or the current HTTP query-session command. Their presence must not be represented as a live general AI analyst until composition, persistence, error mapping, and evaluation gates are complete.

### 1.5 Database connection management

#### Implemented

- Local CSV upload with file size/path/symlink/digest controls.
- Multi-file CSV collection.
- DuckDB introspection, health, explain, and bounded read-only execution behind the common `DataSource` contract.
- Application metadata persistence in restricted PostgreSQL schemas.

#### Missing

- A PostgreSQL **business-source** `DataSource` adapter.
- Encrypted `CredentialStore` implementation and master-key lifecycle.
- Connection create/test/activate/refresh/disconnect use cases.
- Connection pooling and cleanup for user business sources.
- Workspace-scoped source list/detail/health endpoints.
- Drift detection and immutable catalog refresh for a connected PostgreSQL source.

Snowflake, BigQuery, Databricks, and MySQL are visual/future concepts only. They are outside current v1 implementation and must not be enabled by the Stitch source picker.

### 1.6 SQL validation and execution

The deterministic safety pipeline is implemented and reusable:

- one parsed analytical statement only;
- DDL/DML/transaction/admin rejection;
- complete relation/column grounding;
- approved-relationship join checks;
- dangerous-function and sensitive-field policy;
- result/timeout/source bounds;
- non-executing plan checks;
- validation reports bound to candidate, source, catalog, semantic, and policy versions;
- edits invalidate validation, approval, and prior result rows;
- approval is consumed by one bounded attempt;
- idempotency claims and startup reconciliation prevent duplicate state changes/execution;
- SSE progress exposes allow-listed status, never hidden reasoning.

SQL Studio must call these same application use cases. It may not create a second browser-only validation or execution path.

### 1.7 Schema extraction and relationships

Implemented for CSV:

- relation/field/nullability inference;
- immutable catalog versions;
- multi-file relationship proposals;
- explicit relationship selection before activation;
- fail-closed restoration and drift checks.

Current API responses do not expose all metadata depicted by Stitch, including primary/foreign-key markers, cardinality, relationship provenance, row counts, sensitivity labels, or policy-safe samples. The visual ERD therefore requires a richer read model and must not synthesize unsupported metadata in the browser.

### 1.8 Data visualization

Current results are table-first. There is no chart selection engine, chart specification contract, or chart renderer. Stitch charts and KPI cards are visual targets only.

The product specification explicitly excludes automatic chart selection/dashboard generation from the current v1 scope. If charts are later authorized, the backend must return a deterministic, allow-listed visualization descriptor derived from bounded result schema and reviewed semantics. The frontend must not guess business meaning from column names alone.

### 1.9 Query history and saved insights

#### Query history foundation — partial

Durable query-session snapshots, audit events, progress events, result summaries, and feedback already exist when the application database is configured. This is a strong foundation for history detail.

Missing:

- list/search/filter/sort/page query sessions;
- a history-oriented projection and repository query interface;
- delete/archive policy and endpoint;
- explicit rerun semantics;
- post-restart messaging for unavailable ephemeral rows.

#### Saved insights — missing

There is no saved-insight domain aggregate, repository, API, or UI. Stitch library/detail/delete states cannot be enabled until that capability exists. A saved insight should reference immutable query/session artifacts and safe summaries; it must not persist complete raw result rows by default.

### 1.10 Capability summary

| Area | Implemented | Latent | Missing |
|---|---|---|---|
| CSV onboarding | Upload, add files, review, relationships, activate, delete | — | Source list/detail projection |
| PostgreSQL | App metadata storage only | `DataSource`/credential interfaces | Business adapter, credentials, lifecycle APIs/UI |
| AI orchestration | Two reviewed questions + abstention | Strands workflow/model/retrieval/semantic modules | Live composition and open-ended evaluated workflow |
| Validation | SQLGlot safety, catalog grounding, policy, explain/bounds | — | Rich UI projection for all reports only |
| Execution | Explicit approval, idempotency, bounded DuckDB, SSE, paging/export | — | PostgreSQL source execution adapter |
| Schema | CSV catalog + approved relationships | Semantic registry/indexing | Explorer read model, richer metadata, refresh API |
| Visualization | Result table and summary | — | Chart contract/renderer; out of current v1 |
| History | Single-session read + durable snapshots/audit | — | List/search/filter/delete/rerun projection |
| Saved insights | — | — | Domain, persistence, APIs, all UI states |
| Authentication | Local workspace identity only | — | Multi-user auth/authorization; not represented as implemented |

---

## 2. Stitch screens mapped to application routes

The archive manifest is authoritative for the eight retrieved screens. Route names below use the approved navigation model while preserving legacy hash links during migration.

| Stitch screen | Screen ID | Target route | Current coverage | Required behavior before release |
|---|---|---|---|---|
| Landing Page | `node_417472017853162961` | `/` with `/#home` compatibility | Existing landing page and illustrative demo | Visual parity, honest current-source copy, anchor routing that does not switch the app route |
| Workspace Home | `node_11798703661656408530` | `/workspace` with `/#ask` compatibility | Current source-aware question composer | Route-backed source selection, supported/abstention/loading/error states |
| AI Analysis Workspace | `node_14354214249711675996` | `/workspace/queries/:sessionId` | Current active-query state inside `#ask` | Deep-link session load, all workflow states, SQL/results/evidence/approval/execution preserved |
| Data Sources | `node_7660509130156540445` | `/sources` with `/#sources` compatibility | One active CSV onboarding/review flow | Source list/detail; CSV states now; PostgreSQL dialog only after backend exists; unsupported providers disabled/omitted |
| Schema Explorer | `node_10090617691751652097` | `/schema` | `#schema` | Active CSV catalog, searchable ERD and field list, approved inferred links, bounded sample review |
| SQL Studio | `node_5549186182961898147` | `/sql` | Source-bound CodeMirror editor, assistance and reviewed execution at `/#sql` | Session/source context, editor, validate, approval, execute through existing safety use cases; no bypass |
| Query History | `node_13874227780729681672` | `/history` | Implemented at `/#history` | Shared session projection, filtered keyset pages, historical detail, fresh rerun and confirmed hiding |
| Saved Insights | `node_10954599661753751864` | `/insights` and `/insights/:id` | Implemented at `/#insights` and `/#insights/:id` | Save completed analyses, preserve reviewed provenance, refresh with approval and manage independent artifacts |

### Route migration rules

1. Introduce a real route table before adding the fourth application route.
2. Keep `#home`, `#ask`, and `#sources` redirects for existing links and E2E compatibility during migration.
3. Landing-page section anchors must use route-local fragments or controlled scrolling; `#how-it-works` must not be interpreted as an application route.
4. Query sessions and saved insights require stable path identifiers and direct-load behavior.
5. Unknown routes render a deliberate not-found state; they must not silently fall back to source onboarding.
6. Navigation entries remain hidden or labeled unavailable until their owning API capability is ready.

---

## 3. Existing functionality to reuse

### 3.1 Backend deep modules and seams

Reuse these modules rather than duplicating behavior per screen:

| Existing module/seam | Reuse in Stitch implementation |
|---|---|
| `DataSource` protocol | Common CSV/PostgreSQL source behavior and contract tests |
| `CredentialStore` protocol | PostgreSQL credential lifecycle; add an encrypted adapter rather than storing secrets in source records |
| `CsvSourceService` | CSV connection/review states in Data Sources and Schema Explorer |
| `CsvDuckDBAdapter` | Introspection, explain, bounded execution, health, cancellation |
| `ReviewedQueryService` | Current query session, SQL revision, approval, execution, paging, export |
| `WorkflowService` | General workflow state machine once composed |
| `StrandsWorkflowOrchestrator` | Pre-approval orchestration only; never direct execution |
| `ModelProvider` / `RetrievalStore` / `CandidateValidator` | Provider-neutral model, RAG, and deterministic validation boundaries |
| `SQLGlotValidatorFactory` | One validation policy for Workspace and SQL Studio |
| audit, progress, command/execution claim stores | History/event projection and safe retries |
| reviewed-query repository | Session detail and foundation for history projection |
| process-local `ResultStore` | Existing bounded pages/export; keep raw rows ephemeral |
| feedback service/repository | Preserve current feedback and future review-queue entry points |

Do not introduce a new interface merely to mirror a screen. Add a seam only where there will be multiple adapters or a real boundary, such as a `SourceRepository` query projection, `QueryHistoryReader`, or `SavedInsightRepository`.

### 3.2 Frontend components and behaviors

| Existing component/behavior | Reuse/refactor target |
|---|---|
| Editorial Astryx theme | Base for all Stitch screens; extend tokens, do not import Tailwind output |
| `AppShell`, `ProductNav`, `WorkflowSummary` | Shared application shell and responsive navigation |
| `SourceOnboarding` | CSV create/review state inside Data Sources |
| `QuestionComposer` | Workspace Home composer and supported/abstention states |
| `QueryConversation` | Analysis narrative column |
| `QueryArtifactPanel` | Analysis and SQL Studio artifact tabs |
| `QueryResultViews` | Results table, paging, progress, export |
| `QueryTrustControls` | Validation, evidence, approval, execution, revision, feedback |
| typed `api.ts` contracts | Extend by domain rather than making ad-hoc `fetch` calls in screens |
| E2E fixtures and golden CSV flow | Regression baseline for every shell/route migration |

### 3.3 Test assets to preserve

The current web E2E suite already covers the safety-critical golden flow, SQL-edit invalidation, approval/execution, abstention, multi-file relationship approval, retries, pagination, missing rows after restart/failure, responsive widths, and accessibility. These tests are regression requirements, not disposable scaffolding.

---

## 4. Missing functionality and required backend changes

### 4.1 Source registry and PostgreSQL business source

Required domain/application work:

1. Define a workspace-owned source record and status lifecycle shared by CSV and database sources without weakening the existing `DataSource` contract.
2. Implement source list/detail/health readers.
3. Implement an encrypted `CredentialStore` adapter with opaque references, key rotation expectations, redaction, and deletion.
4. Implement `PostgresDataSource` using a separate read-only business credential, approved schemas, statement timeout, row limits, `EXPLAIN`, healthcheck, and cancellation.
5. Add contract tests identical in intent to the CSV adapter contract tests.
6. Add commands for create/test/review/activate/refresh/disconnect. Persist only approved structural metadata and credential references.
7. Detect catalog drift and invalidate approval/execution bindings.

Required HTTP surface (names may follow existing API conventions):

- `GET /workspaces/{id}/sources`
- `GET /workspaces/{id}/sources/{source_id}`
- `POST /workspaces/{id}/sources/postgres`
- `POST /workspaces/{id}/sources/{source_id}/connection-tests`
- `POST /sources/{id}/catalog/refresh`
- existing review and deletion commands generalized without breaking CSV clients

Security prerequisites: encrypted credentials, separate roles, no connection strings in logs/errors/prompts, workspace isolation, SSRF/network policy where deployment permits user-supplied hosts.

### 4.2 Catalog and schema explorer read model

Add a read-oriented catalog projection instead of exposing adapter internals directly. It should return only reviewed metadata:

- catalog/source/version/status;
- relations and fields;
- data types and nullability;
- verified key markers when the source provides them;
- approved relationships with endpoints, cardinality where known, and provenance;
- sensitivity/classification policy where implemented;
- optional row-count estimates labeled as estimates;
- never raw samples by default.

Required endpoints:

- `GET /workspaces/{id}/sources/{source_id}/catalog`
- `GET /workspaces/{id}/sources/{source_id}/catalog/relations/{relation}`

Any sample-row feature requires a separate explicit product/security decision, bounded query, classification check, and audit event. Do not populate Stitch sample cells with invented values.

### 4.3 Compose the general Strands + RAG workflow

Before Workspace Home can accept arbitrary questions:

1. Compose the existing orchestrator, model provider, retrieval store, semantic registry, validator, repositories, and source resolver in the API composition root.
2. Preserve the existing query-session aggregate and command idempotency. Do not create a parallel “agent session” that bypasses it.
3. Define clarification/abstention HTTP commands and typed UI states.
4. Persist artifact references and privacy-shaped workflow snapshots, not hidden reasoning or raw model/provider payloads.
5. Bind every candidate to source/catalog/semantic/retrieval/policy versions.
6. Keep execution outside Strands and reachable only after deterministic validation and explicit approval.
7. Pass the evaluation plan thresholds before replacing the reviewed-question gate.
8. Retain the reviewed-query mode as a deterministic fallback/demo fixture.

### 4.4 Visualization contract

This is deferred unless product scope changes. If authorized:

1. Add a deterministic visualization eligibility/descriptor module after query results are bounded.
2. Support a small allow-list initially: table, bar, line, and KPI only when semantic roles are proven.
3. Return explicit dimensions, measures, formatting, ordering, truncation, and provenance.
4. Reject or fall back to a table when the descriptor is ambiguous.
5. Never send complete raw results to a model for chart selection by default.
6. Treat chart configuration as an artifact bound to the query/session/result schema.

### 4.5 Query history projection

Add a purpose-built read interface over durable sessions/audit data:

- workspace-scoped list with cursor pagination;
- filters for status, source, date, and question text;
- stable sorting;
- safe summary fields only;
- detail link to the authoritative session;
- explicit `result_rows_available` flag;
- archive/delete behavior backed by a documented retention policy;
- rerun as a new query session that repeats validation and approval, never as replay of old approval.

Do not persist raw rows merely to make the History mock look populated.

### 4.6 Saved insight aggregate

Introduce a small domain aggregate only after its product semantics are approved. Minimum safe fields:

- insight ID and workspace ID;
- title and optional user-authored note;
- immutable source query-session ID and artifact fingerprints;
- safe answer/result summary;
- optional reviewed visualization descriptor;
- source/catalog/semantic/policy versions;
- created/updated timestamps and archive/delete state.

Required use cases: save from completed query, list, read detail, rename/note update, archive/delete. Saving must fail if the source session is not in an eligible completed state. Complete raw rows remain excluded by default.

### 4.7 Authentication and workspace identity

The current product uses `local-workspace` and a local avatar. Do not imply accounts, teams, sharing, or role-based permissions in Stitch screens. If multi-user deployment becomes part of scope, authentication/authorization is a separate prerequisite before shared source, history, or insight routes are exposed.

---

## 5. Shared design system and reusable components

### 5.1 Implementation rule

Reproduce the approved Stitch visual system with native Astryx components and centralized theme tokens. Do not copy Stitch's generated Tailwind markup or add shadcn/Tailwind as a second design system.

The archived design system is [`design-references/stitch/design-system/DESIGN.md`](design-references/stitch/design-system/DESIGN.md). The current editorial theme is the starting point, not a competing visual direction.

### 5.2 Token groups

Centralize and document:

- typography: Newsreader display/section headings, Geist UI/body, Geist Mono SQL;
- warm page, surface, elevated surface, muted surface;
- primary ink, secondary ink, disabled ink;
- blue, peach, lilac, sage, and warm semantic tints;
- border strengths and focus outline;
- spacing scale and section/content rails;
- element/container/page radii;
- low editorial shadow only where shown;
- shell widths, navigation widths, composer widths, result rails;
- responsive breakpoints matching approved desktop/tablet/mobile behavior;
- motion durations with reduced-motion behavior.

Theme changes must remain in the Astryx theme source and generated outputs. No page-specific raw color palette.

### 5.3 Reusable layout/components

Build or extract these as product components composed from Astryx primitives:

#### Global

- `MarketingHeader`, `MarketingFooter`.
- `WorkspaceShell`, `WorkspaceSidebar`, `WorkspaceTopBar`.
- `PageHeader` with title, context, and actions.
- `SourceSelector` and `SourceStatus`.
- `LoadingState`, `EmptyState`, `ErrorState`, `NoResultsState`.
- `ConfirmationDialog` wrapper with consistent destructive copy/focus behavior.
- `SearchField`, `FilterBar`, `PaginationControls`.
- `StatusPill` only for semantic status, not decorative labels.

#### Data and trust

- `SqlArtifact` / `SqlEditor` shell.
- `ValidationSummary` and `EvidenceList`.
- `ApprovalBar` and `ExecutionProgress`.
- `ResultTable` with bounded paging/export.
- `SourceCard` / `SourceRow` and `ConnectionDialog`.
- `CatalogTree`, `RelationDetail`, `RelationshipList`, `SchemaCanvas`.
- `QueryHistoryRow` and `InsightCard` only after APIs exist.
- `VisualizationFrame` only after the backend descriptor contract exists.

### 5.4 Responsive behavior

- Desktop: persistent sidebar; split analysis workspace; wide schema canvas.
- Tablet: compact/collapsible navigation; analysis conversation and review switch; no horizontal clipping.
- Mobile: single-column flow, bottom-sheet/drawer navigation where supported, tables horizontally scroll within labeled containers, dialogs fit the viewport, primary approval/execution controls remain reachable.
- No information or safety state may be conveyed by color alone.
- Focus order must follow visual order; dialogs trap/restore focus; status changes use live announcements.

---

## 6. Required frontend dependencies

Dependencies are introduced only when the owning capability begins. Every addition requires license, bundle, accessibility, and vulnerability review.

| Dependency | Decision | Purpose / condition |
|---|---|---|
| React, TypeScript, Vite | Keep | Existing application foundation |
| Astryx | Keep | Sole component/layout/theme system |
| Heroicons | Keep initially | Avoid an icon migration during functional work; wrap product icon use if later standardizing to Stitch's Lucide look |
| `react-router-dom` | Add in route-foundation phase | Nested routes, params, not-found, deep links, legacy hash redirects |
| `@tanstack/react-query` | Add with multi-route server state | Source/session/history/insight caching, invalidation, loading/error states; do not duplicate authoritative domain state |
| CodeMirror 6 packages | Add with SQL Studio | Accessible SQL editing, line numbers, keyboard behavior, syntax highlighting; retain server validation as authority |
| `@xyflow/react` | Add with interactive ERD only | Pan/zoom/select/edges for Schema Explorer; prefer simple Astryx rows/SVG if ERD interaction is not required |
| Chart library | Defer | Add only after visualization contract is approved; evaluate Recharts against accessibility and bundle constraints |
| TanStack Table | Defer/avoid initially | Astryx Table already covers current bounded data; add only for proven history/schema interaction gaps |
| Tailwind / shadcn | Do not add | Conflicts with repository Astryx rules and creates a second design system |
| Monaco Editor | Do not add initially | Larger than required for the approved SQL Studio; reassess only for genuine IDE features |
| Global state store | Do not add initially | Router + React Query + local component state should cover current needs |

---

## 7. Screen-by-screen implementation tasks

### 7.1 Landing Page — `/`

Current reusable behavior: existing editorial landing page and illustrative segmented demo.

Tasks:

1. Match the archived Stitch section order, content rails, typography, atmosphere, capability cards, interactive demo, trust section, CTA, and footer.
2. Keep all demo data explicitly illustrative/synthetic.
3. Use honest v1 copy: CSV/DuckDB/current reviewed workflow. Do not claim Snowflake, BigQuery, Databricks, or working PostgreSQL until implemented.
4. Fix route-local anchors so section navigation does not trigger application route fallback.
5. Preserve keyboard operation for the interactive demo and reduced-motion behavior.
6. Capture desktop/tablet/mobile baselines against `screens/landing-page/reference.png` and `states/interactive-demo.png`.

Release dependency: route foundation and finalized current-capability copy only.

### 7.2 Workspace Home — `/workspace`

Current reusable behavior: source-aware `QuestionComposer` and CSV journey.

Tasks:

1. Implement the approved shell and centered composer without changing supported-question logic.
2. Load/select the current active source through route/server state.
3. Show no-source, source-reviewing, ready, submitting, clarification, abstention, and error states.
4. Preserve reviewed-question examples until the general Strands workflow passes evaluation.
5. Start a query session and navigate to `/workspace/queries/:sessionId`.
6. Keep advanced source/provider claims absent until their APIs exist.

Release dependency: route foundation; current version can ship with CSV reviewed queries.

### 7.3 AI Analysis Workspace — `/workspace/queries/:sessionId`

Current reusable behavior: conversation, SQL/results/evidence tabs, validation, revision, approval, execution, SSE, feedback, paging, export.

Tasks:

1. Split current monolithic `App` rendering into route-level container and presentational panels.
2. Load the session by URL and render all authoritative workflow states.
3. Reproduce the Stitch split layout and responsive conversation/review switch.
4. Preserve candidate revision binding and immediately invalidate approval/result UI after edits.
5. Keep approval and execution distinct; never replace both with a generic “Run” action.
6. Surface clarification/abstention honestly.
7. Render process-restart row unavailability separately from query failure.
8. Keep evidence, validation, source, catalog, limits, and approval state visible.
9. Add save-insight control only after Saved Insight APIs exist.
10. Add charts only after visualization descriptors exist; table is the correct initial result view.

Release dependency: route/session loader. General AI dependency is separate from visual migration.

### 7.4 Data Sources — `/sources`

Current reusable behavior: full CSV create/add/review/activate/delete flow.

Tasks:

1. Build source list and selected-source detail around current CSV onboarding.
2. Implement loading, empty, upload/review, active, drift/error, and delete confirmation states.
3. Preserve explicit relationship approval for multi-file CSV collections.
4. Add connection dialog states from Stitch (`default`, `loading`, `success`, `error`) only for providers backed by real commands.
5. Initially expose CSV only. PostgreSQL appears after source registry, credential store, adapter, test, and activation APIs pass.
6. Keep Snowflake/BigQuery/Databricks/MySQL omitted or visibly future-only; no active connect buttons.
7. Confirm source deletion consequences and audit the command.

Release dependency: source list/read API for full screen. CSV onboarding can be migrated first.

### 7.5 Schema Explorer — `/schema`

The local CSV implementation covers items 1–7 below for the single active collection. The selector reflects the current collection. Switching between persisted collections still depends on the source registry.

Tasks:

1. Add source/catalog selector and version/status context.
2. Implement catalog tree search/filter and relation detail.
3. Render only fields and key/relationship metadata returned by the reviewed catalog API.
4. Implement table/list mode first; add the visual ERD state with pan/zoom/selection only after relationship read model is complete.
5. Show unknown cardinality/key status as unknown, never infer it visually.
6. Add loading, empty, source-unavailable, refresh-in-progress, drift, and error states.
7. Keep samples absent unless a separately approved policy-safe endpoint is implemented.

Release dependency: catalog read model/API. PostgreSQL is not required for initial CSV schema exploration.

### 7.6 SQL Studio — `/sql`

Implemented at `/#sql`. A manual validation creates an independent reviewed session. Imported SQL retains its source context. Each edit clears the current review and requires validation and explicit approval.

Tasks:

1. Define whether Studio opens an existing query session or creates a new manual-SQL session; document this in product/domain specs before code.
2. Use CodeMirror inside the approved Stitch frame.
3. Bind editor context to one source and immutable catalog version.
4. Validate on explicit action or controlled debounce through the same server validator.
5. Display validation, evidence/source context, limits, and candidate fingerprint/revision state.
6. Require explicit approval after every successful validation and after every edit.
7. Execute only through the existing execution command and idempotency claim.
8. Reuse bounded table results/paging/export and row-unavailable state.
9. Do not offer DDL/DML, unrestricted console access, multi-statement execution, or browser-only “safe” checks.

Release dependency: product decision for manual session semantics, route/session API adjustment, CodeMirror.

### 7.7 Query History — `/history`

The implementation uses durable session snapshots, row-free history records, progress timestamps and the existing session detail and result-page endpoints.

Tasks:

1. Implement history reader and list endpoint before building populated UI.
2. Match Stitch populated, loading, empty, no-results, and delete-confirmation states.
3. Add debounced search, status/source/date filters, stable sort, and cursor pagination.
4. Link rows to authoritative analysis detail.
5. Show result-summary availability separately from complete-row availability.
6. Define archive/delete retention semantics before enabling destructive UI.
7. Implement “rerun” as a new session requiring fresh validation/approval.
8. Preserve workspace isolation and avoid SQL/question text in general telemetry.

Release dependency: history projection/API and retention decision.

### 7.8 Saved Insights — `/insights`, `/insights/:id`

Delivery evidence is recorded in the [Saved Insights verification report](design-references/stitch/insights-implementation/VERIFICATION.md).

Tasks:

1. Add saved-insight domain contract, repository, migration, service, and API.
2. Add save action to eligible completed analysis sessions.
3. Match Stitch library, detail, empty, and delete-confirmation states.
4. Preserve provenance: source query, SQL fingerprint, source/catalog/semantic/policy versions.
5. Support title/note editing only through explicit commands and safe text rendering.
6. Do not persist complete raw result rows by default.
7. If charts remain deferred, render table/summary detail rather than fabricated visualizations.
8. Define source deletion behavior for retained insight metadata before release.

Release dependency: entire saved-insight backend vertical slice.

---

## 8. Functional testing and visual QA strategy

### 8.1 Test pyramid

#### Domain/application

- Preserve all current safety and workflow tests.
- Add unit tests for new source lifecycle, catalog read projection, history filters, and saved-insight eligibility/provenance.
- Add PostgreSQL `DataSource` contract tests matching CSV adapter expectations.
- Add credential encryption/redaction/deletion tests.
- Add workflow composition tests proving Strands cannot execute and RAG cannot bypass validation/approval.
- Add visualization descriptor tests only if that feature is authorized.

#### API

- Workspace isolation on every list/detail/command route.
- Idempotency and concurrent retry behavior for all state-changing commands.
- Source credentials and connection strings absent from responses/logs/traces.
- Catalog drift invalidates candidate/approval bindings.
- Cursor/filter/sort contracts for history and saved insights.
- Restart behavior: durable summaries remain; ephemeral rows clearly unavailable.
- Error schemas map to specific UI states without leaking internals.

#### Frontend component/integration

- Route loader and not-found behavior.
- Loading/empty/error/success states for every async screen.
- Candidate edit → validation/approval/result invalidation.
- Dialog focus trap/restore and destructive confirmation.
- Keyboard navigation for shell, tabs, composer, editor, tables, ERD controls.
- Live announcements for connection tests, validation, execution, and deletion.

#### End-to-end

Keep the current golden CSV suite and add:

1. landing → CSV source → catalog review → question → validate → approve → execute → page/export;
2. multi-file relationship approval and unapproved-join abstention;
3. direct-load analysis session route;
4. source list/delete and safe recovery;
5. schema explorer for CSV and approved relationships;
6. SQL Studio edit invalidation and reapproval;
7. history list/search/no-results/detail/rerun;
8. saved insight create/library/detail/delete when implemented;
9. PostgreSQL connection default/loading/success/error using isolated test infrastructure;
10. process restart with durable session but unavailable row pages.

### 8.2 Visual QA

For each screen/state:

1. Use the archived `reference.png` and state PNGs as visual baselines.
2. Capture deterministic screenshots at the Stitch desktop size and repository breakpoints: 1440, 1024, 768, 375, and 320 px widths where applicable.
3. Mask only genuinely nondeterministic timestamps/IDs; do not mask layout defects.
4. Compare section order, content rail, typography, line breaks, spacing, surface color, borders, radii, icons, controls, table density, and responsive transformation.
5. Review overflow at intermediate widths, not only named breakpoints.
6. Verify Newsreader/Geist/Geist Mono actually load before screenshot comparison.
7. Verify focus-visible, zoom at 200%, high-contrast behavior, reduced motion, and no color-only status.
8. Run axe checks on every route and critical modal state.

Pixel comparison is evidence, not the only acceptance criterion. Functional truth and accessibility take precedence where generated Stitch markup conflicts with repository invariants.

### 8.3 Required gates per vertical slice

- relevant Python/unit/API tests;
- relevant web component/E2E tests;
- `make lint-api` when backend changes;
- `make lint-web` when frontend changes;
- `make test-api` for backend behavior;
- production Vite build;
- `npx astryx doctor --built <dir>` with no failures;
- dependency/security audit after dependency changes;
- `make floor` and architecture dependency test;
- browser screenshots for changed routes/states;
- `git diff --check` and documentation consistency review.

No skipped tests, weakened thresholds, checker suppressions, or placeholder behavior are acceptable.

---

## 9. Implementation priorities and dependencies

### Phase 0 — Baseline and contract lock

Goal: prevent visual work from hiding functional regressions.

1. Record current test/build/Astryx baseline and known warnings.
2. Approve this screen/route/capability matrix.
3. Confirm SQL Studio manual-session semantics, history retention, and saved-insight semantics in product/domain docs.
4. Establish deterministic screenshot harness for the eight archived screens/states.

Dependencies: none.

### Phase 1 — Route and design-system foundation

Goal: create the reusable shell without adding unsupported functionality.

1. Add route table, not-found state, and legacy hash redirects.
2. Fix landing route-local anchors.
3. Extract shared marketing/workspace shell components.
4. Consolidate Stitch/Astryx tokens and shared UI states.
5. Introduce React Query only when server-state migration begins.

Dependencies: Phase 0 decisions.

### Phase 2 — Current-functionality visual parity

Goal: deliver Stitch-aligned screens backed entirely by existing behavior.

1. Landing Page.
2. Workspace Home with reviewed-question scope.
3. AI Analysis Workspace with current SQL/results/evidence/approval/execution.
4. Data Sources CSV onboarding/review state.
5. Preserve all golden-flow and safety E2E tests.

Dependencies: Phase 1. No new backend capability required beyond route/session loading refinements.

### Phase 3 — Source registry and Schema Explorer

Goal: support multiple durable source records and honest schema navigation.

1. Source list/detail/health projection and APIs.
2. Catalog read model/API.
3. Data Sources list/detail UI.
4. Schema Explorer list/detail mode.
5. Interactive ERD only after approved relationship metadata is complete.

Dependencies: Phase 1; can overlap late Phase 2 after shell stability.

### Phase 4 — PostgreSQL business source

Goal: add the second real `DataSource` adapter promised by v1 planning.

1. Encrypted credential store.
2. PostgreSQL adapter and contract tests.
3. Connection/test/review/activate/refresh/disconnect use cases and APIs.
4. Stitch connection dialog states and source health UI.
5. Security, drift, cancellation, and isolation tests.

Dependencies: Phase 3 source registry; security prerequisites are blocking.

### Phase 5 — General Strands + RAG workflow

Goal: replace the two-question gate only after evaluated correctness/safety.

1. Compose latent workflow modules into the API.
2. Add clarification/abstention commands and projections.
3. Run evaluation plan and meet thresholds.
4. Expand Workspace Home examples/copy only after the capability is proven.

Dependencies: stable source/catalog resolution from Phase 3; PostgreSQL is optional for CSV-first general workflow but required for PostgreSQL claims.

### Phase 6 — SQL Studio

Goal: expose manual SQL as another safe query-session entry point.

1. Complete product/domain decision.
2. Add CodeMirror and route container.
3. Reuse validator, approval, execution, result, export, and audit paths.
4. Add dedicated safety and accessibility tests.

Dependencies: Phase 1, stable session API, and Phase 0 semantic decision. It does not depend on general AI.

### Phase 7 — Query History

Goal: expose durable session history without persisting raw rows.

1. History reader/API.
2. Loading/empty/no-results/populated/detail states.
3. Search/filter/pagination.
4. Archive/delete and rerun after retention semantics are approved.

Dependencies: durable production metadata and route foundation. May begin before Phase 5.

### Phase 8 — Saved Insights

Goal: add an auditable saved-artifact vertical slice.

1. Domain/repository/migration/service/API.
2. Save action from eligible completed sessions.
3. Library/detail/empty/delete states.
4. Provenance, deletion, and privacy tests.

Dependencies: Phase 7 history/session projections and approved saved-insight semantics.

### Phase 9 — Visualization, only if scope is approved

Goal: add honest charts without undermining semantic correctness.

1. Backend descriptor contract and deterministic eligibility.
2. Accessible chart renderer and table fallback.
3. Analysis and Saved Insight integration.
4. Evaluation and visual QA.

Dependencies: reviewed semantics, bounded results, and explicit product-scope change. This phase is not required for the current v1.

### Dependency summary

```text
Baseline decisions
  └─ Routing + design system
       ├─ Current-flow visual parity
       ├─ Source registry + catalog API
       │    ├─ Schema Explorer
       │    ├─ PostgreSQL source
       │    └─ General Strands/RAG composition
       ├─ SQL Studio
       └─ Query History
            └─ Saved Insights
                 └─ Optional visualization
```

---

## Definition of done for the complete Stitch implementation

### Current scoped phase — local review delivery, 2026-12-04

- [x] Retrieve and archive the Stitch landing HTML, CSS, tokens and available graphics. Original screenshot unavailable from MCP; use the clearly identified local source rendering.
- [x] Implement the landing-scoped design system and every major landing section.
- [x] Capture the running app at the 1440 × 3629 Stitch viewport; inspect side-by-side, overlay and difference artifacts.
- [x] Verify loaded fonts, responsive layouts, navigation, demo state changes, copy, accessibility and reported section fixes.
- [x] Pass all eight browser regression tests, production build, lint, Astryx doctor, architecture test, dependency audit and constraint floor guard.
- [x] Preserve backend/internal screen source against the pre-redesign checkpoint.
- [x] Document modified files, remaining visual differences and limitations in the verification report.

Stop here for user review. This delivery does not certify exact pixel parity or authorize release of the listed visual/product-scope deviations. The complete eight-screen definition below remains future work; it is not the scope of this stage.

### Landing section correction — 2026-12-03

- [x] Compile and load the landing-scoped Stitch theme so custom spacing, colors and gradients resolve; leave the workspace theme unchanged.
- [x] Replace section-wrapper grid styling in How it works and Trust with Astryx Grid/GridSpan containers.
- [x] Center nonshrinking pastel icon tiles beside their copy; restore desktop step arrows and single-column mobile layouts.
- [x] Give the SQL preview a bounded full-width container, readable line breaks and wrapping; preserve its copy action.
- [x] Verify the two sections in browser at 1133px desktop and 390px mobile widths; section scroll width equals available width.
- [x] TypeScript/Vite build and lint completed; Astryx doctor reports zero failures. Generated declaration triple-slash warnings, font-service verification warnings and styling advisories remain.

This checkpoint covers the two reported section defects, not completion of the full landing-page visual-parity phase. The code preview still uses Astryx syntax/header styling rather than the Stitch window decoration. Full-page fidelity and the remaining phase gates are still pending.

### Landing grid correction — 2026-12-03

- [x] Apply actual Grid/GridSpan containers to the product preview, capability cards, interactive demo, sample charts and footer.
- [x] Remove opaque default section fills that obscured theme gradients and chart bars.
- [x] Bound demo SQL/chart columns with zero-minimum grid tracks and wrapping SQL.
- [x] Update demo assertions to the approved Stitch sample while preserving the prohibition on a live Schema explorer link.
- [x] Responsive landing/onboarding test passes at 320, 375, 768, 1024 and 1440 widths; SQL/Results/Answer switching passes. Browser inspection confirms product bars render inside the demo.
- [x] Production build passes after the grid changes.

Remaining visual work includes source logos, tab/step treatments, preview details, grain and reference-scale spacing. The phase remains in progress.

### Hero and capability refinement — 2026-12-03

- [x] Add all three floating hero cards from Stitch, including the exact revenue SVG paths, sample values, rotations and offsets. Hide them below the reference desktop breakpoint.
- [x] Correct the central preview window to the reference 896px maximum width within its 1024px composition.
- [x] Add a contained surface primitive for cards and previews, eliminating nested Section edge-to-edge padding behavior.
- [x] Match capability card alpha colors, seven-bar heights/opacities, Lucide icons and primary-button arrow icons.
- [x] Verify desktop cards visually and pass the five-width responsive test after containing rotated decorative overflow.
- [x] Production build and lint pass (generated declaration and bundle-size warnings remain); Lucide dependency installation reports zero vulnerabilities.

The preview and sample charts are illustrative only. Full-page fidelity verification and remaining stage gates are still outstanding.

### Source marks and preview details — 2026-12-03

- [x] Transcribe Stitch's source SVG marks and Lucide snowflake/layers into a reusable source strip.
- [x] Add circular demo step indicators and theme-scoped underline selection controls, retaining keyboard/radio interactions.
- [x] Add the shared brand mark, window dots, sidebar icons and prompt icons to the illustrative preview.
- [x] Match hero top/bottom spacing and add the reference repeating-radial grain to hero and CTA backgrounds.
- [x] Browser inspection confirms preview details render; production build and responsive demo test pass.

Stitch MCP was rechecked: the landing screen still reports 1440 × 3629 with an empty screenshot object. The archived reference PNG is a render of the retrieved Stitch HTML, not a downloaded original screenshot. Footer fidelity, code surface details and final full-page comparison remain open.

### Browser-comment section corrections — 2026-12-04

- [x] Verify the current Stitch how-it-works and trust sections against the archived source. The browser annotations show the earlier editorial landing layout; the active route now uses the Stitch landing.
- [x] Match step titles to Stitch's 16px/22px title token and trust titles to its 14px/20px label token, with semantic level-three headings.
- [x] Preserve contained icon/text rows and the existing tablet stacking breakpoint. Format the SQL preview across six lines to avoid splitting identifiers in the narrow column; copied SQL remains unchanged. This extra line is an intentional readability difference from the five-line reference.
- [x] Verify no clipped section content at widths 320, 375, 768, 1024, 1133 and 1440. Landing/onboarding browser test passes, including accessibility, demo tabs, copy and CTA navigation.
- [x] Inspect desktop and mobile screenshots in `design-references/stitch/implementation/sections-1133.png`, `how-it-works-375.png`, and `trust-375.png`.
- [x] Production build and lint pass; Astryx doctor reports 20 pass, 3 warnings, zero failures. Existing generated-declaration and bundle-size warnings remain.

This correction changes `LandingSections.tsx`, `SqlWindow.tsx`, the landing browser test and this plan. No backend or internal application screen changes were made for these browser comments.

The overall implementation is complete only when:

1. All eight approved screens and every archived state have a real route/state backed by implemented behavior, or are explicitly excluded by an approved product-scope decision.
2. Visual comparison at required viewports confirms the Stitch hierarchy and system without importing a second UI framework.
3. Existing CSV functionality, safety workflow, feedback, paging, export, audit, idempotency, and recovery remain intact.
4. No UI claims unsupported integrations or capabilities.
5. PostgreSQL is presented as connected only after its business-source adapter, credential lifecycle, tests, and health/catalog flow pass.
6. Schema, history, and saved-insight screens use authoritative backend projections rather than mock browser data.
7. SQL Studio cannot bypass deterministic validation, version binding, approval, bounded execution, or audit.
8. RAG remains evidence-only and Strands remains pre-approval orchestration-only.
9. Raw rows, credentials, hidden reasoning, and unreviewed corrections remain excluded from prompts, embeddings, telemetry, and durable history by default.
10. Required lint, type, architecture, coverage, security, build, Astryx, accessibility, E2E, and visual QA gates pass with no weakened constraints.

