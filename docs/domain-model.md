# Domain Model

Use [the glossary](../GLOSSARY.md) for canonical definitions. This document records ownership, state, relationships, and invariants.

## Context boundary

The product has one domain context: converting an approved business question into one exact, reviewable, safely executable query. Provider SDKs, web frameworks, SQL engines, databases, and vector stores are implementation details outside this model.

## Model overview

```text
Workspace
├── DataSource ── DataCatalog
├── SemanticDefinition versions
├── KnowledgeDocument versions
└── QuerySession
    ├── UserQuestion ── Intent
    ├── EvidenceBundle ── QueryPlan ── SQLCandidate
    ├── ValidationReport ── Approval ── QueryExecution
    └── QueryResultSummary ── Feedback ── ReviewCandidate
```

## Aggregate ownership

### Workspace

Owns source registrations, semantic assets, verified queries, policy configuration, and query sessions. Version-one has one local user but retains a workspace boundary so uploaded files and source metadata never mix accidentally.

### DataSource

Represents one PostgreSQL connection or one related CSV collection. It owns source identity, type, dialect, lifecycle status, catalog versions, and credential reference—not credential material.

States: `draft → reviewing → active → disabled → deleted`.

Invariants:

- Only an `active` source may execute queries.
- Deleting a source revokes its credential reference and removes associated uploaded files, while privacy-safe historical audit records may retain the deleted source identifier.
- Cross-file CSV joins require an approved relationship in the active catalog.

### DataCatalog

An immutable versioned snapshot of queryable structures. It contains relations, fields, types, keys, relationships, sensitivity classifications, and source capabilities. Re-introspection creates a new version; it never mutates the version attached to a past query session.

### SemanticDefinitionSet

An immutable approved version of entities, metrics, dimensions, relationships, synonyms, and business glossary entries. Draft generation is allowed, but only an approved version participates in retrieval or execution.

### QuerySession

Owns the lifecycle of one user question. It records every material artifact by immutable version and exposes a user-facing state:

```text
received
  → understanding
  → needs_clarification ──┐
  → retrieving            │
  → planning              │
  → validating            │
  → blocked               │
  → awaiting_approval     │
  → executing             │
  → succeeded             │
  → failed                │
  → abstained             │
                          └──→ understanding
```

`blocked`, `succeeded`, `failed`, and `abstained` are terminal for one candidate path. A revised question or SQL edit creates a new candidate path within the session; it does not rewrite prior history.

## Core value objects

### Intent

Contains requested entities, metrics, dimensions, filters, ordering, time scope, expected grain, output shape, and unresolved terms. It is safe to display and is not hidden chain-of-thought.

### EvidenceBundle

Contains immutable references and excerpts selected from catalog versions, semantic definitions, knowledge documents, and verified queries. Every item has source, version, retrieval reason, and relevance score. Evidence can support a candidate but cannot mark it valid.

### QueryPlan

Contains selected data sources, relations, approved join paths, metrics/formulas, dimensions, filters, grain, dialect, assumptions, and expected result shape. A material unresolved assumption prevents SQL from reaching approval.

### SQLCandidate

Contains the exact SQL text, normalized fingerprint, dialect, source, catalog version, semantic version, evidence bundle, plan, and author (`agent` or `user`). It is immutable. Editing creates a new candidate.

### ValidationReport

Contains parse results, statement classification, referenced objects, relationship checks, sensitive-data checks, policy checks, resource-plan findings, warnings, and a final disposition: `passed`, `needs_clarification`, or `rejected`.

A passed report means the candidate satisfies configured deterministic checks. It does not assert that the business answer is correct.

### Approval

Authorizes exactly one SQL candidate fingerprint under exact source, catalog, semantic, and policy versions. It may be `granted`, `consumed`, `expired`, or `invalidated`. Approval cannot transfer to another candidate and is consumed by one execution attempt.

### QueryExecution

Records one bounded attempt with timestamps, source, candidate fingerprint, applied limits, status, database query identifier where available, row count, duration, bytes/plan statistics when available, and sanitized error. It never owns credentials.

### QueryResultSummary

Contains result columns, row count, truncation status, aggregate/display summary, and a reference to an ephemeral or user-requested export. Full rows are not part of the default audit model.

### Feedback and ReviewCandidate

Feedback captures the user judgment and optional corrected meaning/SQL. A correction becomes a `ReviewCandidate`; human approval may promote it to a versioned Verified Query and an evaluation case. Rejection or pending review has no retrieval effect.

## Cross-cutting invariants

1. A query executes only when source, catalog, semantic, policy, SQL fingerprint, passed validation, and granted approval all match.
2. Any SQL edit or relevant version change invalidates validation and approval.
3. A QueryExecution consumes one Approval, whether it succeeds or fails.
4. Relationships used in a QueryPlan must exist in the approved catalog or semantic definition version.
5. Sensitive fields require explicit policy permission; model generation cannot grant it.
6. Audit history is append-only from the domain perspective.
7. Retrieval evidence and model output cannot override deterministic policy results.
8. Raw rows and secrets are not domain events or audit attributes by default.

## Edge cases that define boundaries

- Two CSV files both contain `customer_id`, but no relationship is approved: the agent must clarify or ask for relationship confirmation; name similarity is insufficient.
- “Revenue” has gross and net metric definitions: the session enters `needs_clarification`; retrieval rank cannot silently choose one.
- A user edits `SELECT` to `DELETE`: the old approval is invalidated and the new candidate is rejected before any database call.
- The source schema changes after validation: version mismatch invalidates approval and requires a new catalog, plan, and validation.
- A query times out: the approval is consumed, the execution is recorded as failed, and retry requires a new approval.

## SQL Studio sessions

A Studio tab belongs to one active workspace, source and catalog version. Import copies a candidate
with its origin session and question. Each explicit validation starts an independent reviewed
session. The original analysis keeps its approval state. An edit immediately detaches the tab
from the validated candidate and its results. Run requires approval of the current fingerprint.

History is a workspace-scoped view of reviewed sessions. List visibility is independent
of the session state machine. Historical runs and their approvals remain distinct from
freshly validated candidates. The display date records the latest session transition.

## Saved insight

A saved insight identifies an original successful session, exact SQL, fingerprint, candidate revision and catalog, semantic and policy versions. Its latest run carries a separate revision, source-bound session, schema, count, truncation flag and execution duration. Rename and refresh advance the artifact version. Hiding a history entry leaves the independently owned artifact accessible.
