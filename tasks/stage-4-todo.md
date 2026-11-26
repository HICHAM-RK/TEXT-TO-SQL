# Stage 4 Strands Workflow and Model Generation Tasks

## Slice 1 — Understanding and events

- [x] Define allow-listed user-safe workflow events.
- [x] Parse strict structured Intent outcomes.
- [x] Start answerable, clarification, and abstention paths.
- [x] Reject malformed output and hidden-reasoning fields.

## Slice 2 — Clarification

- [x] Record the focused clarification question and user answer.
- [x] Resume through understanding without rewriting prior events.
- [x] Bound clarification loops and fail closed.

## Slice 3 — Retrieve, plan, and generate

- [x] Retrieve workspace-scoped evidence.
- [x] Parse catalog-grounded Query Plans.
- [x] Generate immutable SQL Candidates bound to exact evidence and versions.
- [x] Reject unsupported relations, fields, and assumptions before validation.

## Slice 4 — Validate, explain, await approval

- [x] Hand candidates to deterministic validation only.
- [x] Produce a user-safe explanation without hidden reasoning.
- [x] Reach `awaiting_approval` only with a matching passed Validation Report.
- [x] Prove no workflow method can execute business SQL.

## Slice 5 — Providers and replay

- [x] Implement Claude through Bedrock behind `ModelProvider`.
- [x] Add deterministic provider fakes and sanitized failure behavior.
- [x] Integrate Strands as fixed orchestration only.
- [x] Add recorded answerable, clarification, abstention, and provider-error replays.

## Stage checkpoint

- [x] Clarification/abstention correctness reaches `>=90%` on the current suite.
- [x] Hidden reasoning is absent from events, logs, and audit records.
- [x] Five-axis review has no unresolved required findings.
- [ ] `make check`, isolated replay checks, and CI pass.
