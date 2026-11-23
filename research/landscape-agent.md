# Text-to-SQL landscape

**Research date:** 2026-11-18
**Project context:** This project aims to translate natural language into safe, executable SQL, ground generation in a target schema, and validate and explain results. This review prioritizes first-party repositories, product documentation, and original/seminal papers. Product capabilities and limitations are time-sensitive; links below are the evidence for each claim.

## Executive summary

Text-to-SQL has moved from “generate a query from table names” toward an end-to-end data agent. The strongest production pattern is not a model alone: it is a semantic layer plus metadata/document retrieval, schema and value grounding, constrained generation, execution-time checks, governed database access, and a feedback/evaluation loop.

The main gap is trust in messy enterprise environments. Modern systems can produce syntactically valid SQL, but correctness still depends on ambiguous business terms, undocumented joins, metric definitions, permissions, dialect differences, stale metadata, and whether the query answers the intended question. Spider 2.0 makes this gap explicit: its real-world enterprise tasks involve long SQL, large schemas, documentation, and multi-step workflows, and the paper reports that contemporary models still need substantial improvement for enterprise use.

For this project, the best differentiated position is a database-agnostic, safety-first agent that makes uncertainty visible and proves correctness before execution. A useful product should be able to say “I need clarification,” show the chosen tables/joins/metric definitions, validate against the target dialect and permissions, execute read-only with resource limits, and return SQL plus an evidence-backed explanation.

## What the major open-source projects actually build

### RAT-SQL (Microsoft)

RAT-SQL is a research implementation for relation-aware schema encoding and schema linking, published at ACL 2020. Its core contribution is a neural parser that represents relations among question tokens and schema elements, rather than treating the schema as an undifferentiated string. The official repository is a research codebase and includes training/evaluation instructions and dependencies around Spider/WikiSQL; it is not a production database gateway or governance layer. [Repository](https://github.com/microsoft/rat-sql) · [ACL paper](https://aclanthology.org/2020.acl-main.677/)

**Strength:** explicit schema relations and linking address the central grounding problem in multi-table databases.
**Limitation/gap:** the benchmark/task framing is supervised semantic parsing; deployment still needs metadata ingestion, dialect handling, authorization, query safety, execution feedback, and business semantics. The repository’s age and research-oriented dependencies also make it a foundation to study, not a turnkey agent.

### PICARD (ServiceNow)

PICARD is an incremental constrained-decoding method. During autoregressive generation it parses candidate tokens and rejects continuations that cannot form valid SQL, using a parser/grammar rather than merely asking a language model to “write valid SQL.” The official implementation accompanies the EMNLP 2021 paper and demonstrates gains on Spider and CoSQL. [Repository](https://github.com/ServiceNow/picard) · [EMNLP paper](https://aclanthology.org/2021.emnlp-main.779/)

**Strength:** prevents many syntax/grammar failures and improves a fine-tuned model without requiring a new language model architecture.
**Limitation/gap:** syntactic validity is not semantic correctness. PICARD does not decide whether a join is business-valid, whether a metric is defined correctly, whether the user is authorized to see a column, or whether the query is affordable and safe to run. It is a component for a larger pipeline.

### SQLCoder / sql-eval (Defog)

SQLCoder is an open-weight family fine-tuned specifically for natural-language-to-SQL generation. The project provides model variants, local installation paths, database metadata/querying UI integration, and an evaluation framework called sql-eval. Its training description emphasizes human-curated questions over multiple schemas; the repository separately documents code and model-weight licenses, so users must check both before commercial redistribution. [Official repository](https://github.com/defog-ai/sqlcoder) · [model release](https://defog.ai/blog/open-sourcing-sqlcoder/)

**Strength:** practical local deployment, SQL-specialized weights, and a ready evaluation story; it is a useful baseline where data cannot be sent to a hosted model.
**Limitation/gap:** a specialized generator still relies on the quality and completeness of the supplied schema/context. The project is primarily model and evaluation tooling, not a complete semantic catalog, policy engine, query firewall, cost governor, or multi-turn clarification system. Its reported results are tied to its evaluation setup and should not be treated as evidence of performance on a new enterprise schema.

### Benchmarks that reset the target

Spider 1.0 established cross-database compositional generalization and execution accuracy as a standard evaluation frame. Spider 2.0 is more relevant to this project: it contains 632 enterprise-oriented workflow problems, with Spider 2.0-Lite designed around prepared metadata/documentation and BigQuery, Snowflake, and SQLite settings. The authors explicitly characterize real enterprise text-to-SQL as substantially harder than earlier benchmarks. [Spider 2.0 project](https://spider2-sql.github.io/) · [paper](https://arxiv.org/abs/2411.07763)

**Implication:** evaluate more than exact string match. Use execution correctness, result equivalence, safety/policy violations, clarification quality, latency/cost, and abstention/calibration. Include the project’s actual schemas and business questions in a private regression set; Spider/BIRD-style scores are useful baselines, not a release gate by themselves.

## What commercial/data-platform tools build

### Snowflake Cortex Analyst

Cortex Analyst converts natural-language questions into SQL through a semantic model/semantic view containing business names, descriptions, relationships, metrics, synonyms, and example/verified queries. Snowflake’s documentation explicitly says schema-only prompting misses business process and metric knowledge. The API can return text, suggestions, and SQL; Snowflake documents RBAC integration and an evaluation workflow for semantic views. [Product documentation](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst) · [REST API](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst/rest-api) · [evaluation](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst/evaluations)

**What it gets right:** semantic grounding, enterprise access control, managed serving, conversational fallback/suggestions, and evaluation of the semantic layer.
**Limitations/opportunity:** it is Snowflake-centric and asks the customer to build and maintain Snowflake semantic assets. This leaves room for a portable semantic contract, automatic metadata/metric discovery, migration across warehouses, and a transparent “why this query” trace. Snowflake currently recommends Cortex Agents for newer agent workflows, which reinforces that text-to-SQL is becoming one tool inside a broader orchestrator.

### Databricks Genie

Genie is a natural-language interface to curated business data in Databricks. The documentation describes spaces configured with data, instructions, sample questions, and trusted assets; Genie translates questions to SQL and supports follow-up interaction. Databricks documents a review/feedback workflow and the ability to inspect generated SQL/results. [Talk to Genie](https://docs.databricks.com/aws/en/genie/talk-to-genie) · [Genie spaces](https://docs.databricks.com/aws/en/genie/set-up)

**What it gets right:** conversational analysis around governed Databricks data, reusable instructions/examples, and human review of generated answers.
**Limitations/opportunity:** the product’s quality is coupled to a curated Databricks workspace and the customer’s instructions/knowledge assets. A database-agnostic agent can differentiate through connectors, portable metadata, deterministic policies, and a stronger execution sandbox across Postgres, SQLite, BigQuery, Snowflake, and other targets.

### Gemini in BigQuery / Conversational Analytics

Gemini in BigQuery generates GoogleSQL from natural-language prompts using recently viewed or explicitly selected tables, can modify existing SQL, and offers data-insight and conversational-analysis experiences. Google’s documentation warns that output can be plausible but factually incorrect and recommends validating generated output. The current experience is explicitly tied to BigQuery/Google Cloud and, for some features, English and preview availability. [SQL generation](https://docs.cloud.google.com/bigquery/docs/write-sql-gemini) · [overview](https://docs.cloud.google.com/bigquery/docs/gemini-overview) · [AI in BigQuery](https://docs.cloud.google.com/bigquery/docs/ai-introduction)

**What it gets right:** tight integration with schema-aware query editing, execution, charts/insights, and the warehouse UI.
**Limitations/opportunity:** Google’s own warning confirms that generation is not a correctness guarantee. The product is cloud- and dialect-specific, and a user still has to validate semantics. A differentiated project can make validation, provenance, clarification, and safe execution first-class rather than leaving them as user diligence.

## Common architecture patterns

Across these systems, the recurring layers are:

1. **Context acquisition:** inspect schemas, column descriptions, sample values, foreign keys, views, documentation, metric definitions, and prior verified queries.
2. **Relevance selection:** retrieve only the tables/columns/definitions relevant to the question; large schemas make full-schema prompting expensive and noisy.
3. **Planning and generation:** decompose the question, identify entities/metrics/time windows, then generate dialect-specific SQL.
4. **Constrained validation:** parse SQL, check referenced objects and types, enforce an allow-list/read-only policy, and optionally use constrained decoding (PICARD-style).
5. **Execution feedback:** run an EXPLAIN or bounded dry run, inspect errors/result shape, repair where safe, and stop after a small retry budget.
6. **Answer contract:** return SQL, assumptions, selected sources, warnings/uncertainty, and a concise result explanation—not just a number.
7. **Evaluation and learning:** log question/context/SQL/result/feedback and turn verified examples into regression tests and semantic assets.

## Gaps and differentiated opportunities

### 1. Trust and abstention as product features

Most vendors expose generated SQL, but the user still has to judge whether the query expresses the business question. Build an explicit confidence/coverage report: unresolved terms, inferred joins, metric definitions used, assumptions, and reasons to ask a clarification question. Treat “cannot answer safely” as a successful outcome.

### 2. Portable semantic layer

Commercial products gain accuracy by attaching semantics to one platform. Build an open, versioned semantic contract that can map concepts to multiple dialects and warehouses: entities, relationships, dimensions, measures, synonyms, row/column policies, and verified queries. Import from information_schema/dbt/catalog metadata where possible, but require human approval for high-impact definitions.

### 3. Safe execution gateway

Put the agent behind a database adapter with read-only credentials, statement allow-listing, timeout/row/bytes limits, EXPLAIN/dry-run support, PII masking, and audit logs. Add dialect-aware linting and a deterministic query AST policy layer. This is a meaningful differentiator from a model-only repository and directly matches the project’s stated safe-execution goal.

### 4. Evidence-backed repair loop

Use database errors, schema inspection, and bounded result checks to repair queries, but never silently change meaning. Show each repair and require confirmation when the change affects joins, filters, aggregation grain, or sensitive data. Store successful repairs as test cases.

### 5. Evaluation for real workflows

Create a local harness that measures execution/result correctness, semantic approval, safety violations, clarification/abstention, latency, and token/database cost. Include adversarial cases: ambiguous “revenue,” duplicate joins, nulls, time zones, row-level permissions, prompt injection in metadata, and expensive Cartesian products. Track both pass rate and false-confidence rate.

### 6. Smaller/private deployment with quality controls

SQLCoder demonstrates the appeal of local specialized models, while PICARD demonstrates that decoding constraints help. A practical product can route simple queries to a small local model, escalate difficult cases to a stronger model, and keep schema/values private. The differentiator is the routing and verification system, not claiming that one model is universally best.

## Recommended initial product wedge

Build a **portable, safe Text-to-SQL workbench** for a small number of well-supported dialects (start with SQLite/Postgres plus one warehouse). The minimum credible loop is:

1. connect read-only and introspect schema/constraints/sample values;
2. retrieve relevant schema and semantic context;
3. generate a dialect-specific query;
4. parse and policy-check it before execution;
5. run a bounded EXPLAIN/dry run, repair only with visible changes;
6. show SQL, assumptions, sources, result, and confidence;
7. save user-approved queries as verified examples and rerun them in CI.

This wedge is narrower than a general BI copilot but creates a defensible asset: a portable semantic/evaluation corpus and an auditable safety layer. It also gives the project a concrete way to outperform “chat over schema” demos without needing to train a frontier model.

## Source notes

- Primary research sources used: the official RAT-SQL, PICARD, and SQLCoder repositories; the original RAT-SQL, PICARD, and Spider 2.0 papers; and first-party Snowflake, Databricks, and Google Cloud documentation linked inline.
- Product limitations marked as “opportunity” are reasoned implications from the documented scope and architecture, not claims that the vendors cannot address the issue in other products or future releases.
- Do not compare benchmark numbers across papers without matching dataset version, database split, execution environment, prompting/tools, and evaluation metric.
