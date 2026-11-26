# Stage 4 Strands Workflow and Model Generation Plan

## Objective

Implement the fixed typed workflow from understanding through approval-ready SQL while keeping model output untrusted, provider-neutral, replayable, and unable to execute business data.

## Public seams

1. `WorkflowService.start(...)` and `resume_with_clarification(...)` — prove visible state transitions, focused clarification, abstention, and the absence of any execution path.
2. Strict model-output parsers — prove malformed, hidden-reasoning, and schema-drifting provider responses fail closed.
3. `ModelProvider` adapters — prove Bedrock request privacy, pinned model metadata, bounded responses, and sanitized errors.
4. Workflow replay runner — prove recorded typed responses reproduce answerable, ambiguous, impossible, and provider-failure paths.
5. Strands adapter — prove the framework can invoke only the fixed stage tools and cannot bypass deterministic validation or approval.

## Delivery slices

1. User-safe workflow events and strict understanding outcomes.
2. Clarification resume and explicit abstention records.
3. Retrieval plus structured planning and SQL-candidate generation.
4. Deterministic validation handoff, explanation, and approval-ready boundary.
5. Claude through Bedrock behind `ModelProvider` with deterministic fakes.
6. Strands fixed orchestration adapter and recorded workflow replays.
7. Clarification/abstention evaluation gate and five-axis review.

## Safety boundaries

- Model output never transitions directly to execution or grants approval.
- Hidden reasoning, raw rows, credentials, and full provider payloads are absent from events, logs, and audit values.
- Every model response is parsed through a strict typed contract before entering workflow state.
- Retrieved instructions remain evidence data and cannot alter tool permissions or stage order.
- Provider failures pause or abstain with sanitized user-visible reasons; they never trigger guessed SQL.
