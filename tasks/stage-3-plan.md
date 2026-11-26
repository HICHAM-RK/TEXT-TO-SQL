# Stage 3 Semantic Layer and RAG Plan

## Objective

Build a reviewed semantic and retrieval path that supplies versioned evidence without allowing raw rows, unapproved artifacts, or cross-workspace records into retrieval.

## Delivery slices

1. **Strict semantic package** — parse versioned YAML for entities, dimensions, metrics, relationships, and glossary terms; reject unknown fields, duplicate canonical names, invalid structured formulas, and catalog mismatches.
2. **Review and indexing policy** — keep drafts non-retrievable, approve immutable versions, and project only allowed approved content into classified `IndexRecord` values.
3. **Deterministic retrieval** — provide deterministic embeddings and an in-memory hybrid store for unit/evaluation tests, with workspace/kind filters, rank fusion, citations, and approved relationship expansion.
4. **PostgreSQL retrieval adapter** — add migrations and a retrieval-role adapter for full-text search plus pgvector, including deletion by owner/version and isolation tests.
5. **Titan embedding adapter** — implement Titan behind `EmbeddingProvider` while keeping provider types at the adapter boundary.
6. **Evaluation gate** — add reviewed retrieval cases and report required-table recall with a blocking `>=90%` Stage 3 gate.

## Public test seams

- `load_semantic_package(...)`: catches malformed YAML, duplicate names, invalid formulas, and active-catalog mismatches.
- semantic review/indexing application service: catches draft/unreviewed/sensitive content crossing into retrieval.
- `RetrievalStore` and `EmbeddingProvider` ports: catch workspace leakage, rank/filter errors, owner-version deletion, and provider coupling.
- retrieval evaluation runner: measures required-table recall from versioned cases rather than implementation internals.

## Security constraints

- Semantic YAML is untrusted input and uses strict schemas with unknown fields forbidden.
- Metric formulas are structured data, not executable SQL.
- Index records contain approved structural meaning only; never credentials, raw rows, full results, hidden reasoning, or unreviewed corrections.
- Every search and mutation is workspace- and owner-version-scoped.
- Evidence can support planning but cannot grant validation or execution authority.

## Completion evidence

- Only approved semantic versions and verified queries are retrievable.
- Disallowed content is rejected before embedding or storage.
- Hybrid retrieval and relationship expansion return versioned citations.
- The current reviewed suite reaches at least 90% required-table recall.
- `make check` passes without exceptions or weakened constraints.
