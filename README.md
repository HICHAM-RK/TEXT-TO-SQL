# Text-to-SQL Agent AI

A trust-first workbench that translates natural-language business questions into evidence-backed, validated SQL and waits for explicit approval before bounded execution.

## Status

Product, domain, architecture, security, evaluation, and delivery decisions are specified. An interactive Astryx UI prototype exists in `prototype/`; implementation will evolve it into `apps/web` and build the first complete vertical slice with CSV/DuckDB before PostgreSQL.

## Goals

- Ground questions in an approved data catalog and semantic layer.
- Clarify ambiguity and expose evidence, assumptions, joins, and validation.
- Enforce deterministic read-only controls and explicit execution approval.
- Support CSV/DuckDB and PostgreSQL in version one through one data-source contract.

## Project documents

- [Product specification](docs/product-spec.md)
- [Domain model](docs/domain-model.md) and [glossary](GLOSSARY.md)
- [Architecture](docs/architecture.md)
- [Security model](docs/security-model.md)
- [Evaluation plan](docs/evaluation-plan.md)
- [Implementation plan](docs/implementation-plan.md)
- [Landscape research](research/landscape-agent.md)

Implementation setup instructions will be added during Stage 0 of the implementation plan.
