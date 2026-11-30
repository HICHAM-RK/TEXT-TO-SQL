# Stage 7 Production Web Integration Plan

## Objective

Replace prototype-only frontend state with the authoritative Stage 6 API while preserving the
light-first editorial design in `DESIGN.md`, the fixed trust workflow, and every backend safety
boundary.

## Audit findings

- React 19 and Vite render one hash-routed landing page plus analysis and data-source views. Astryx
  owns layout, controls, theme tokens, focus behavior, and responsive navigation.
- The visual foundation already follows the approved warm-paper, serif-display, neutral application
  direction. Desktop and 375 px checks show no overflow or console errors, but the pre-source screen
  exposes a dense seven-step tracker before a question exists.
- CSV upload, multi-file catalog inspection, relationship selection, activation, deletion, reviewed
  query approval, execution, and export have UI surfaces.
- The client contract predates Stage 6: state-changing query calls omit `Idempotency-Key`, catalog
  activation immediately submits a hard-coded question, session types omit durable result summaries,
  and results assume rows are always embedded in the command response.
- The UI does not yet call SQL revision, paged results, progress SSE, or feedback endpoints. It has
  no real query-history listing endpoint, semantic-definition review endpoint, or clarification
  command to consume; those controls must remain absent until an authoritative backend seam exists.
- The current backend supports only the two reviewed revenue questions and visibly abstains from
  unsupported questions. The composer must state this limitation and never substitute sample output.

## Design contract

- Screen job: connect and review a CSV collection, ask one question, inspect the exact server-owned
  candidate and evidence, explicitly approve one bounded attempt, then inspect or download actual
  rows and optionally submit feedback.
- Primary action changes by authoritative phase: inspect source → approve catalog → ask → review SQL
  → approve and run → review result.
- Application surfaces stay quiet and nearly flat. Marketing gradients remain on the landing page;
  status uses text plus icons rather than decorative color alone.
- At narrow widths, navigation becomes a drawer and query review/results replace the conversation in
  the same main region. Tables scroll within their labeled region.
- Reject: generic chat bubbles, fabricated answers, local-only execution enablement, nested card
  dashboards, hidden SQL provenance, or controls for unavailable features.

## Delivery slices

1. Align the typed client with Stage 6: explicit idempotency keys, complete session states and result
   summaries, SQL revision, progress replay, paged results, export, and feedback contracts.
2. Separate catalog activation from question submission and add an accessible, source-aware question
   composer with honest supported-question guidance and abstention/error states.
3. Load result pages from the server, support bounded pagination and unavailable-after-restart states,
   and keep execution enabled only for the exact current validated candidate.
4. Add SQL revision/revalidation, observable progress, and feedback/review-queue affordances without
   bypassing validation or approval.
5. Add browser journey coverage for single-file success, relationship-required abstention, SQL edit
   invalidation, execution failure, paged results, feedback, disconnect/retry, and workspace isolation.
6. Complete responsive/accessibility review at 320, 375, 768, 1024, and 1440 px; capture screenshots,
   run Astryx, the full repository gate, and a five-axis review.

## Done when

- A browser completes the real CSV journey from upload through a server-returned result page.
- Every state-changing request carries a stable per-command idempotency key and execution never
  becomes available from client-only state.
- Loading, empty, abstained, blocked, failed, unavailable, and success states are visible and honest.
- SQL, evidence, validation, source, execution bounds, result summary, and feedback provenance remain
  discoverable.
- Responsive, keyboard, focus, contrast, reduced-motion, and table-overflow checks pass.
- Frontend lint/build, Astryx doctor, backend gates, dependency audits, and CI pass.
