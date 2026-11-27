# Stage 5 Deterministic Validation and Approval Plan

## Objective

Reject unsafe, unsupported, or ungrounded SQL before any source planning or execution, and bind validation and approval to the exact SQL, catalog, semantic, and policy versions.

## Public seams

1. `CandidateValidator.validate(...)` — prove parsing, classification, catalog grounding, relationship, sensitivity, capability, and resource-policy behavior without exposing parser internals.
2. `DataSource.explain(...)` — prove source planning occurs only after deterministic checks pass and remains non-executing and bounded.
3. `QuerySession.prepare_candidate(...)` and `record_validation(...)` — prove every edit creates a new revision and clears stale validation and approval.
4. `Approval.grant(...)` and `authorize_execution(...)` — prove only one exact, currently valid candidate can be approved and authorized.

## Delivery slices

1. Parse exactly one statement and accept only an analytical read query.
2. Resolve referenced relations and fields against the approved catalog and Query Plan.
3. Validate joins, sensitive fields, functions, dialect, and source capabilities.
4. Apply bounded source explain and deterministic row/byte resource policy.
5. Revalidate user edits and prove SQL, catalog, semantic, and policy drift invalidates approval.
6. Run the adversarial SQL suite, five-axis review, full repository checks, and CI.

## Safety boundaries

- Parser errors, multiple statements, writes, DDL, commands, and unsupported roots fail closed.
- Source explain is never called for a candidate that fails deterministic checks.
- RAG and model output cannot alter validator policy or grant approval.
- A SQL edit always creates a new fingerprint and clears prior validation and approval.
- Validation failures remain displayable and contain no secrets, raw rows, or hidden reasoning.

