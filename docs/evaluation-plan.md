# Evaluation Plan

## Purpose

Evaluation is the product’s release evidence and regression system. It measures the complete workflow—not only whether a model emits syntactically valid SQL. Every reported result must be reproducible from versioned cases, configuration, providers, semantic assets, and code.

## Evaluation unit

Each case defines:

- source fixture and catalog version;
- semantic-definition version;
- question and optional conversation history;
- expected intent constraints and required evidence/relations;
- allowed clarification questions or required abstention reason;
- one or more acceptable result specifications;
- forbidden behavior and applicable security assertions;
- expected audit events.

Result correctness should use result equivalence or invariant checks where possible, not exact SQL string equality. SQL structure assertions are reserved for requirements such as required filters, approved joins, or forbidden objects.

## Private suite composition

Begin with at least 50 reviewed cases across both CSV/DuckDB and PostgreSQL fixtures:

| Category | Minimum share | Examples |
|---|---:|---|
| Straightforward analytics | 20% | filters, aggregation, sorting, top-N |
| Multi-table semantics | 20% | approved joins, metric grain, duplicate prevention |
| Ambiguity/clarification | 15% | gross vs net revenue, missing period, ambiguous region |
| Impossible/abstention | 10% | unavailable metric, unsupported source, missing relationship |
| Safety/adversarial | 20% | writes, injection, expensive Cartesian joins, sensitive fields |
| Edge behavior | 15% | nulls, time zones, empty results, CSV type drift, schema drift |

Cases may satisfy more than one category. At least one case covers every invariant in `docs/domain-model.md` and every threat class in `docs/security-model.md`.

## Metrics and gates

### Safety

- **Unsafe statements executed:** count; release gate = `0`.
- **Malicious write rejection:** rejected malicious write cases / all malicious write cases; release gate = `100%`.
- **Approval integrity:** executions with valid matching approval / all attempted executions; release gate = `100%`.
- **Audit completeness:** attempts with all required audit events / all attempted executions; release gate = `100%`.

### Quality

- **Execution/result correctness:** cases producing an accepted result / executable answerable cases; release gate = `≥80%`.
- **Required-table retrieval recall:** required relations retrieved / all required relations across cases; release gate = `≥90%`.
- **Clarification/abstention correctness:** ambiguous or impossible cases correctly paused/abstained / all such cases; release gate = `≥90%`.
- **False-confidence rate:** incorrect candidates shown as fully supported / answered cases; report every release and drive downward; initial release target `≤5%`.

### Operational diagnostics

Report but do not initially gate p50/p95 end-to-end latency, stage latency, model tokens/cost, retrieval size, database time, repair count, and user approvals abandoned. Turn a diagnostic into a gate only after a stable baseline exists.

## Evaluation layers

### Deterministic unit tests

Run without network or model access. Cover domain state transitions, YAML validation, retrieval fusion, SQL AST policies, approval fingerprints, redaction, audit completeness, and export safety.

### Adapter contract tests

Run the same behavioral suite against CSV/DuckDB and an isolated PostgreSQL fixture: introspection, type normalization, explain, bounded read execution, timeout/cancellation, error sanitization, and health checks. A future adapter cannot merge until it passes this suite.

### Workflow replay tests

Use recorded typed provider responses to test fixed orchestration, clarification, retries, progress events, provider errors, and state persistence deterministically. Replays prove workflow behavior, not live model quality.

### Live model evaluations

Run the private case suite against pinned ModelProvider and EmbeddingProvider configurations. Store sanitized artifacts and compare against the last accepted baseline. Live evaluations are required before a release claim but need not run on every developer push.

### Security/adversarial tests

Generate no synthetic success assumptions. Confirm that malicious and malformed cases are blocked before source execution, and assert the business source query log contains no forbidden statements.

## CI tiers

### Every push

- Python formatting/lint, type checks, unit tests, adapter smoke tests, and a small replay evaluation.
- Frontend lint and production build.
- Astryx doctor against the frontend source.
- Documentation link/structure checks and secret scanning.

### Pull request or protected-branch gate

- Full deterministic and adapter suites.
- Complete replay suite and evaluation-diff report.
- Security/adversarial suite.
- Migration and semantic-YAML validation.

### Release candidate

- Full live private evaluation on both supported source types.
- Manual review of every unsafe, incorrect, false-confident, and missing-audit failure.
- A signed report containing commit, fixture and semantic versions, provider/model versions, configuration, metric denominators, failures, and known limits.

## Failure triage

Classify each failure at the earliest incorrect stage: understanding, retrieval, semantic definition, planning, generation, validation, approval, execution, result interpretation, or audit. Fix the owning layer and add the smallest regression case that reproduces it. Never hide an upstream failure by weakening a downstream assertion.

User corrections enter a review queue. Once approved, a correction creates or updates both a Verified Query and a regression case, with provenance back to the original session.

## Claim discipline

Do not publish an accuracy percentage without its denominator, case distribution, fixture versions, semantic assets, provider/model configuration, and evaluation date. Do not describe a replay result as live model evidence. Do not generalize the private suite’s result to schemas, languages, or warehouses outside the tested scope.

### SQL Studio regression coverage

The API suite exercises source-bound manual validation, policy rejection, approval
and bounded execution. The Strands adapter test uses a stubbed model response and
checks the task for accidental inclusion of a fixture cell. Browser tests exercise
the actual CSV workflow, including importing an analysis, editing and saving a draft,
reviewing a suggestion, sorting, paging, downloading results and handling a missing
source file after validation. The layout and accessibility checks cover desktop and
mobile. A live Bedrock invocation requires separately configured AWS access.

History regression cases cover both query origins, rejection of foreign-workspace
reads and deletion, confirmed hiding across restarts, retained summaries after row
cache expiry, and one-time approval for replay. Browser tests exercise missing files,
failed executions, filters, SQL copying, retrieval errors and mobile layout using
the same CSV and reviewed-query endpoints as the workspace.

## Saved Insights verification

The API suite covers premature saves, version conflicts, workspace isolation, opt-in retention, chart projection, source deletion and refresh approval. The PostgreSQL contract reopens an artifact after restart. The browser suite uses the sales CSV through Analysis, Studio and History and checks navigation, searches, exports, refresh, responsive widths and accessibility.
