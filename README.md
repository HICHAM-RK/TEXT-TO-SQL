![Text-to-SQL demo showing a six-month revenue question, SQL approval, monthly revenue chart, seven-table schema and the same query in SQL Studio](docs/media/text-to-sql.gif)

# Text-to-SQL Agent AI

Ask questions about your CSV files in plain English, review the SQL, and run it locally. For example, if one file lists the quantity sold and another lists product prices, you can ask which products generated the most revenue without merging the spreadsheets by hand.

**Current support is CSV only.** Analyze a single file or join multiple related CSVs in one collection. Direct connections to PostgreSQL and other databases are coming soon.



[View the chart as a still image](docs/media/text-to-sql.png) · The walkthrough uses sample data. “Sales database” is an illustrative collection name.

## How it works

1. **Import your files.** Open **New analysis**, select related CSVs together and click **Inspect CSV**. Each file becomes a table named after the file.
2. **Check the relationships.** In **Data sources**, review the inferred columns and types. Select the matching keys you trust and approve the catalog. You can inspect the joins in **Schema explorer**.
3. **Ask a question.** Return to **Workspace**, choose the collection and type your question. For questions beyond the built-in tools, configure Gemini in **Settings**, test the connection, save it and enable AI for the question.
4. **Review and run.** Check the proposed SQL, especially the joins, filters and calculation. Validation checks whether the query is allowed. You decide whether it answers your question. Approve it to run once.
5. **Explore the results.** Inspect the returned rows, use a chart where available, or open **SQL Studio** to edit the query. Changes require fresh validation and approval.

## Run locally

Install Git, Make, [uv](https://docs.astral.sh/uv/), Python 3.12 or newer, Node.js 22.13 or newer, npm and Docker Compose. Start Docker, then run the following in a terminal.

```bash
git clone https://github.com/HICHAM-RK/text-to-sql-agent-ai.git
cd text-to-sql-agent-ai
cp .env.example .env
make install
make compose-up
make dev-api
```

Leave the API running. In another terminal, open the same project directory and run `make dev-web`. Open [the workspace](http://localhost:5173/#ask). If the app cannot reach the backend, check [API health](http://localhost:8000/api/v1/health).

Docker starts PostgreSQL for local development. DuckDB runs the CSV queries locally. When you enable Gemini, the app shares your question and approved schema with the provider. Raw CSV rows stay local by default. AI calls may consume your provider quota.

## Try a multi-file analysis

Select all four files in the [sample CSV folder](apps/api/tests/fixtures/csv_mvp/related) together. Approve these three relationships.

| From | To |
| --- | --- |
| `customers.customer_id` | `orders.customer_id` |
| `orders.order_id` | `order_items.order_id` |
| `order_items.product_id` | `products.product_id` |

With Gemini enabled, ask **“What is total revenue by customer region? Calculate revenue as quantity times unit price.”**

You should get **North = 21** and **South = 18** for regions with orders. To check the answer yourself, run this query in SQL Studio after reviewing it.

```sql
SELECT c.region, SUM(i.quantity * p.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o ON c.customer_id = o.customer_id
JOIN order_items AS i ON o.order_id = i.order_id
JOIN products AS p ON i.product_id = p.product_id
GROUP BY c.region
ORDER BY revenue DESC
```

## Development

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
