# Text-to-SQL Agent AI

A trust-first workbench that translates natural-language business questions into evidence-backed, validated SQL and waits for explicit approval before bounded execution.

## Status

Stage 0 is complete. The accepted Astryx prototype is the web application in `apps/web`; the typed FastAPI foundation, local PostgreSQL/pgvector services, evaluation smoke test, and CI quality gates are operational. Stage 1 implements the framework-independent domain contracts and provider interfaces before the first CSV/DuckDB vertical slice.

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
