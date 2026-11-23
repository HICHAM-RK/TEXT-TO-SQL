# Text-to-SQL Agent web application

React/Astryx application for the trust-first Text-to-SQL workbench. The current interface is an interactive prototype; Stage 7 connects it to authoritative API state.

## Run locally

```bash
npm install
npm run dev
```

## Production build

```bash
npm run lint
npm run build
npx astryx doctor --built src
```

The prototype demonstrates the Strands workflow, RAG-backed semantic evidence,
generated SQL review, deterministic safety checks, and query results.
