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

- [ ] Retrieve workspace-scoped evidence.
- [ ] Parse catalog-grounded Query Plans.
- [ ] Generate immutable SQL Candidates bound to exact evidence and versions.
- [ ] Reject unsupported relations, fields, and assumptions before validation.

## Slice 4 — Validate, explain, await approval

- [ ] Hand candidates to deterministic validation only.
- [ ] Produce a user-safe explanation without hidden reasoning.
- [ ] Reach `awaiting_approval` only with a matching passed Validation Report.
- [ ] Prove no workflow method can execute business SQL.

## Slice 5 — Providers and replay

- [ ] Implement Claude through Bedrock behind `ModelProvider`.
- [ ] Add deterministic provider fakes and sanitized failure behavior.
- [ ] Integrate Strands as fixed orchestration only.
- [ ] Add recorded answerable, clarification, abstention, and provider-error replays.

## Stage checkpoint

- [ ] Clarification/abstention correctness reaches `>=90%` on the current suite.
- [ ] Hidden reasoning is absent from events, logs, and audit records.
- [ ] Five-axis review has no unresolved required findings.
- [ ] `make check`, isolated replay checks, and CI pass.
