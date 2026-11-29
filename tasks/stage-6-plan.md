# Stage 6 API, SSE, Audit, and Results Plan

## Objective

Turn the safe query workflow into a durable, retry-safe application surface with resumable progress,
complete privacy-shaped audit history, bounded result access, feedback review, and allow-listed
telemetry.

## Public seams

1. Query-session command API — stable error semantics, validated commands, and idempotency keys for
   every command that can duplicate state or execution.
2. Query-session repository — persist and atomically transition the authoritative session snapshot
   without storing complete result rows.
3. Execution-claim store — atomically claim one idempotency key and request fingerprint before
   consuming an approval or calling a business source.
4. Audit store — append candidate, validation, approval, blocked execution, attempted execution,
   outcome, feedback, and deletion events without arbitrary payloads.
5. Progress-event store and SSE endpoint — ordered event IDs, replay after `Last-Event-ID`, safe
   heartbeats, and no hidden reasoning or private rows.
6. Result store — ephemeral bounded pages and spreadsheet-safe downloads; durable state retains only
   the result summary.
7. Feedback/review queue — corrections remain pending until explicit human review.
8. Telemetry sink — allow-listed structured logs and OpenTelemetry spans with request correlation,
   bounded attributes, and redaction tests.

## Delivery slices

1. Complete append-only query audit around candidate, validation, approval, blocked execution,
   execution attempt, and outcome.
2. Atomically idempotent execution commands with same-key replay, payload-conflict rejection, and
   in-flight conflict handling plus restart reconciliation for unknown outcomes.
3. Durable PostgreSQL CSV-source, query-session, execution-claim, audit, and progress-event adapters
   with migrations and isolated adapter contract tests.
4. Ordered progress events plus resumable SSE replay and disconnect tests.
5. Durable result summaries plus ephemeral bounded paging and existing safe CSV downloads.
6. Feedback commands and a non-retrievable pending review queue.
7. Request correlation, structured allow-listed telemetry, OpenTelemetry spans, and redaction tests.
8. End-to-end CSV approval/execution replay, restart, audit-completeness, full repository gate, and
   five-axis review.

## Operational questions

1. Did a command execute once, replay safely, conflict, or remain in flight?
2. Which safe workflow stage failed, and was the failure before or after source execution began?
3. Does every execution attempt have a complete audit sequence and final sanitized outcome?
4. Can a disconnected client resume progress without losing events or seeing private data?

## Safety boundaries

- An idempotency key is claimed atomically before execution and is bound to a request fingerprint.
- Unknown command and execution outcomes are finalized explicitly and are never silently retried.
- Audit, logs, spans, SSE events, and durable summaries exclude raw rows, credentials, uploaded file
  contents, full prompts/responses, and hidden reasoning.
- Complete result rows remain ephemeral and workspace/session scoped.
- Feedback cannot influence retrieval until explicit review approval.
