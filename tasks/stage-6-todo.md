# Stage 6 Checklist

- [x] Append complete privacy-shaped audit events for every candidate and execution path.
- [x] Honor execution idempotency keys atomically across retries and concurrent requests.
- [x] Persist authoritative sessions, claims, audit, and progress events in PostgreSQL.
- [x] Resume ordered SSE progress from `Last-Event-ID` without leaking private data.
- [ ] Store durable result summaries while keeping bounded pages and rows ephemeral.
- [ ] Add feedback and a pending, non-retrievable human review queue.
- [ ] Add request correlation, allow-listed logs/spans, RED metrics, and redaction tests.
- [ ] Pass restart, disconnect, retry, concurrency, audit-completeness, and workspace-isolation tests.
- [ ] Complete five-axis review and update owning documentation.
- [ ] Pass `make check`, audits, repository hygiene, and CI.
