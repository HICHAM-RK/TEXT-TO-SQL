# Text-to-SQL API

FastAPI application layer for the trust-first Text-to-SQL workbench.

```bash
uv sync --extra dev
uv run uvicorn text_to_sql_api.api.main:app --reload
```

The health contract is available at `GET /api/v1/health`. Domain contracts and provider seams are introduced in Stage 1; framework code must remain outside the domain package.
