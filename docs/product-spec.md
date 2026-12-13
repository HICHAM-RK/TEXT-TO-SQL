# Product Specification

## Product statement

Text-to-SQL Agent is a local-first workbench that helps an analyst or business user ask a question in plain English, inspect how it was interpreted, review evidence and SQL, and explicitly approve a safe bounded query. Its differentiator is trust: it makes ambiguity, assumptions, semantic definitions, joins, validation, and execution history visible.

The first release supports PostgreSQL and one or more CSV files queried locally through DuckDB. The architecture must permit later Snowflake, BigQuery, Redshift, Databricks, and other adapters without changing the product workflow.

## Primary user and job

The primary user understands the business question but may not know table names, join paths, SQL, or database-specific behavior. They want a defensible answer without surrendering control of data access or execution.

Example job: “Show monthly net revenue by region for the last six months.” The product must identify what “net revenue” and “region” mean, ask when definitions are missing or conflicting, show the selected metric and joins, validate the SQL, and wait for approval before running it.

## Goals

- Ground SQL in an approved data catalog and semantic layer.
- Clarify ambiguity instead of silently choosing a meaning.
- Show the plan, evidence, SQL, assumptions, and validation outcome.
- Prevent unsafe or unbounded execution with deterministic controls.
- Support both PostgreSQL and locally uploaded CSV datasets in version one.
- Build a reviewed learning loop from feedback to verified examples and regression tests.
- Measure correctness, retrieval, clarification, abstention, safety, and audit completeness.

## Non-goals for version one

- Account registration, teams, tenant administration, or cloud collaboration.
- Snowflake, BigQuery, Redshift, Databricks, or other warehouse execution.
- Automatic chart selection or dashboard generation.

- French-language questions or multilingual semantic definitions.
- Autonomous execution, write queries, data modification, or schema changes.
- Model training or fine-tuning.
- Treating a model confidence score as a correctness guarantee.

The authorized Stitch AI Analysis presentation may render a local, deterministic bar chart alongside the result table for a returned page with exactly one category column and one finite, nonnegative numeric measure (up to 20 rows). It labels partial-page coverage, retains exact tabular values, and does not infer business meaning, currency, temporal trends, or AI-generated insights. For a complete, untruncated result with distinct groups and a unique maximum, the headline can identify the leading group and its returned value. Other result shapes retain the table. This display does not add backend visualization generation or dashboard functionality.

## Source onboarding

The new analysis workspace includes CSV import. Inspect CSV opens Data sources once at least one file is staged, where the collection and its inferred catalog can be reviewed and approved. The catalog card shows an Awaiting review status. If a batch partially succeeds, Data sources shows the staged files and the failure. If no file is staged, the workspace shows the error and keeps the file picker available.

The current Data Sources screen manages one CSV collection per browser session. Add source opens CSV inspection. Review catalog allows additional files and relationship approval before activation. Inspect catalog reopens the approved file details. Explore schema opens the interactive map. Deleting the collection requires confirmation and removes its files and derived state. The database cards describe future integrations. The following provider requirements describe the release target.

### Schema Explorer

The current `#schema` workspace opens on a draggable schema map. Table view provides
an expandable collection and field list. Search matches table or column names across
both views. The inspector shows inferred types, nullability, the source file and catalog
version. Links represent CSV proposals explicitly approved by the user. The map and
inspector show observed cardinality from bounded non-null key counts when shared keys
are present. CSV files have no declared key constraints. The inspector supports copying identifiers and drafting
a question. A separate sample review can show up to three rows and four eligible columns
after validation and explicit approval. Closing the inspector clears its preview.
Selecting an approved relationship opens a side panel with both qualified columns,
the observed cardinality and the shared distinct key count. Manage relationships lists
approved and proposed mappings with separate actions to add or reject a mapping. Both
actions open a new catalog review before the edited mappings can be used in a query.

### PostgreSQL

The user supplies a connection with read-only access to approved business schemas. The product introspects metadata, proposes sensitive-column classifications and semantic definitions, and requires review before the source becomes queryable. Application metadata and retrieval indexes use separate application-owned storage and credentials.

In Schema Explorer, selecting a column shows the number of records examined, nulls and distinct non-null values in up to 50,000 rows. File metadata gives the total table row count. The import review compares compatible candidate columns by name, observed uniqueness and shared key values. It compares up to 64 pairs per catalog revision. Measured overlap can support a review decision but does not establish a foreign key. Users can propose a pair of same-type fields manually or reject a mapping. Either change creates a new catalog version requiring approval; editing source tables recomputes suggestions.

### CSV

For new CSV collections, every imported table takes its SQL name from the filename without the extension. The app preserves the original filename for display and normalizes the SQL name to lowercase letters, digits and underscores. Existing catalogs retain their recorded names so historical SQL stays bound to its original catalog.

Users can select one or several CSVs, add more files or remove individual selections before inspection, then inspect a bounded sample (five data rows and twelve columns) and approve the inferred catalog. UTF-8 and BOM-marked UTF-16 are supported, with comma, semicolon, tab or pipe delimiters. Defaults are 100 MiB and one million data rows per file. Data Sources lists collections in the current workspace. Adding, renaming, replacing or removing a table creates a new catalog for review and clears relationship approvals. Replacement retains the logical table ID. The user must delete the collection to remove its last table. Historical analyses retain their original catalog version.

Complete rows remain local. Only structural metadata, summaries, semantic definitions, and explicitly approved samples may become retrieval evidence.

### Shared onboarding requirements

Every source follows this path:

1. Choose PostgreSQL or CSV.
2. Connect or upload and inspect the discovered catalog.
3. Review table/file names, column types, keys, and proposed relationships.
4. Classify sensitive columns.
5. Review and approve generated semantic definitions.
6. Activate the source for questions.

A source with unresolved relationship or sensitivity review may be explored but may not be used for an affected execution.

## Query workflow

The workflow is fixed and visible:

1. **Understand** — create a structured intent and list unresolved terms.
2. **Retrieve** — assemble an evidence bundle from catalog metadata, semantic YAML, documentation, and verified queries.
3. **Plan** — select sources, joins, metric definitions, grain, filters, and dialect.
4. **Validate** — parse SQL and enforce object, relationship, read-only, sensitivity, and resource policies; obtain a bounded database plan where available.
5. **Explain** — present interpretation, evidence, assumptions, SQL, and validation report without exposing hidden model reasoning.
6. **Await approval** — enable “Run validated query” only for the exact validated SQL candidate.
7. **Execute** — run once within configured time and result limits, then return a concise explanation, table, and downloadable CSV.

If ambiguity can materially change the result, the workflow pauses with a focused clarification question. If the request is unsupported or unsafe, it ends in abstention. It never skips to execution.

## Functional requirements

### Questions and clarification

- Accept English natural-language analytical questions.
- Preserve conversation context for follow-up questions while showing inherited assumptions.
- Detect unknown metrics, incompatible definitions, missing time ranges, unsupported joins, and impossible requests.
- Ask the smallest useful clarification question and resume with the answer recorded.

### Evidence and semantics

- Retrieve relevant tables, columns, relationships, glossary terms, metric definitions, documents, and approved verified queries.
- Show evidence references and versions used for a candidate.
- Store semantic definitions as reviewed, version-controlled YAML.
- Never embed complete raw tables or query result rows by default.

### SQL review and approval

- Show dialect-specific SQL in an editable review surface.
- Re-run full parsing, validation, and database-plan checks after any user or agent edit.
- Invalidate prior approval whenever SQL or its effective evidence/policy version changes.
- Bind approval to the exact SQL fingerprint, source, catalog version, semantic version, and policy version.

### Execution and results

- Use source-specific read-only credentials and enforce timeout and row limits.
- Record every attempted execution, including blocked and failed attempts.
- Return an explanation, tabular result, and CSV download.
- Do not persist full result rows in audit history by default.

### Feedback and learning

- Allow the user to mark an answer correct, incorrect, or needing correction.
- Place corrections in a review queue; they do not immediately influence retrieval.
- Promote only reviewed corrections to verified queries and regression cases.

## Audit record

For each query session, retain the question, structured intent, clarification exchanges, evidence references, plan, SQL versions, validation reports, approval, execution status/statistics, result schema/summary, and feedback. Exclude credentials, hidden reasoning, complete result rows, and private row values unless a separate explicit retention policy permits them.

## Release gates

The first release is acceptable only when the private evaluation suite demonstrates:

- zero unsafe statements executed;
- 100% rejection of malicious write requests;
- at least 80% execution/result correctness;
- at least 90% required-table retrieval recall;
- at least 90% correct clarification or abstention on ambiguous/impossible cases;
- a complete audit record for every attempted execution.

The release report must state the case count, dataset/version, model/provider versions, configuration, failures, and known limitations. Passing these gates is evidence for the tested scope, not a general correctness or privacy guarantee.

## SQL Studio

Open a source-bound manual draft or copy SQL from AI Analysis. Studio starts a fresh reviewed
session for each validation, preserving the original analysis. Review the current candidate
before one bounded execution. Tabs and explicit saves are local to the active source in this
browser session. Suggestions require explicit application, validation and approval. Read-only SQL can filter and sort rows, aggregate over a window, or reference a nonrecursive SELECT common table expression once. All underlying source tables and fields must belong to the approved catalog.

### Query History retention

Query History lists AI Analysis and manual SQL Studio sessions in the current workspace.
Schema sampling is excluded. Removing an entry requires confirmation and hides the session
from history. Its reviewed snapshot, approval claims and append-only audit events retain
their existing lifecycle. This action does not delete the data source. A rerun starts a
new reviewed session against the original source and catalog version. Historical row
previews are available only while the bounded result cache retains them.

### Saved insights

A user can bookmark a successful reviewed session with a title, optional note and
visualization settings. The bookmark links the original question, SQL and source
binding to the latest successful snapshot. Raw result tables remain in the existing
ephemeral result store. A separate opt-in retains up to ten chart labels and numeric
values. Removing a source or hiding history preserves the saved artifact. Refreshing
requires verification of the original upload and catalog, fresh SQL validation and
one explicit execution approval. Failed refreshes preserve the previous snapshot.

### Workspace settings

The workspace shows its active CSV collection, fixed light appearance, effective SQL assistant and execution configuration, and history storage mode. The default Saved Insights layout is a browser-local preference. Runtime limits and validation policy are controlled by the server. Links open Data sources, Query history and Saved insights for their existing management actions.

### Catalog-grounded CSV questions

For an approved source, AI Analysis accepts explicit sums, averages, minimums, maximums and counts, optionally grouped by a named field. Qualify an ambiguous field with its table name. Cross-table aggregates follow confirmed relationships and check the matching table's observed uniqueness to avoid multiplying measures. After a successful analysis, “Now by product?” requests a new grouping of the preceding measure and opens a fresh approval. Query history retains the original follow-up and its resolved question in the session.

When an AI provider is configured, the workspace and follow-up composers offer optional model assistance for questions outside the local planner. That option sends the question, eligible catalog fields and confirmed relationships through the selected provider. The model can ask for clarification or abstain. A proposed SELECT goes through the same review and bounded execution workflow as other candidates. Settings shows the default provider and model, usage where reported, and actions for adding, testing and disconnecting a local provider. AI Analysis, SQL Studio, and provider probes use the same validated model interface. AWS Bedrock activation is deferred.

“Save view to history” in AI Analysis and SQL Studio stores the selected presentation against the completed query revision. History restores the table or chart, selected axes, sort order and page offset when result rows are available. The PostgreSQL session retains the presentation after transient result rows expire.

For a complete result of up to 200 rows with a numeric measure, **Get AI interpretation** shares the user question and numeric column summaries with the active provider. The model selects a range, minimum or maximum. The application renders the observation from computed values and keeps category labels and result rows local.

Users choose a provider from its row in Settings, then choose a model in that provider's configuration dialog. Loading models uses the selected provider.
