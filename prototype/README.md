# QueryProof UI prototype

Interactive Astryx prototype for the trust-first Text-to-SQL agent.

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
