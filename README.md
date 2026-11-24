# Text-to-SQL Agent AI

A trust-first workbench that translates natural-language business questions into evidence-backed, validated SQL and waits for explicit approval before bounded execution.

## Status

Stages 0 and 1 are complete. The monorepo foundation, local PostgreSQL/pgvector services, CI gates, framework-independent domain model, exact validation/approval binding, provider-neutral ports, and reviewed CSV/PostgreSQL evaluation fixtures are operational. Stage 2 builds the first executable vertical slice with safe CSV onboarding and DuckDB.

## Goals

- Ground questions in an approved data catalog and semantic layer.
- Clarify ambiguity and expose evidence, assumptions, joins, and validation.
- Enforce deterministic read-only controls and explicit execution approval.
- Support CSV/DuckDB and PostgreSQL in version one through one data-source contract.

## Local development

Prerequisites: [uv](https://docs.astral.sh/uv/), Node.js 22.13 or newer, npm, and Docker Compose.

```bash
cp .env.example .env
make install
make compose-up
```

Run the applications in separate terminals:

```bash
make dev-api
make dev-web
```

- API health: `http://localhost:8000/api/v1/health`
- Web application: `http://localhost:5173`

Run the complete local quality gate with `make check`. See `make help` for individual commands.

## Repository structure

```text
apps/api/       FastAPI backend and tests
apps/web/       React/Astryx web application
data/demo/      Versioned, non-sensitive demo datasets
evals/          Versioned evaluation cases and fixtures
infra/          Local infrastructure bootstrap files
semantic/       Version-controlled semantic definitions
```

## Project documents

- [Product specification](docs/product-spec.md)
- [Domain model](docs/domain-model.md) and [glossary](GLOSSARY.md)
- [Architecture](docs/architecture.md)
- [Security model](docs/security-model.md)
- [Evaluation plan](docs/evaluation-plan.md)
- [Implementation plan](docs/implementation-plan.md)
- [Landscape research](research/landscape-agent.md)
