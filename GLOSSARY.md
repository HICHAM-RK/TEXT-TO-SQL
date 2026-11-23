# Text-to-SQL Agent

Canonical language for the product domain. These terms describe the product independently of any framework or storage technology.

## Data and meaning

**Workspace**:
A private working area containing data sources, semantic definitions, query sessions, and audit history.
_Avoid_: Project, tenant

**Data Source**:
A connected collection of queryable business data, such as a database or a set of uploaded files.
_Avoid_: Database when files are also meant, connector

**Data Catalog**:
The approved structural description of a data source, including tables, columns, types, constraints, and relationships.
_Avoid_: Schema when the broader catalog is meant

**Semantic Definition**:
A human-approved business meaning attached to data, including entities, metrics, dimensions, synonyms, and valid relationships.
_Avoid_: Prompt, semantic hint

**Metric**:
A named business measurement with an approved formula, grain, filters, and time behavior.
_Avoid_: KPI unless the organization explicitly classifies it as one

**Verified Query**:
A question and SQL pair that a human has approved as a reusable example for a particular catalog and semantic definition version.
_Avoid_: Golden query unless it belongs to an evaluation case

## Question lifecycle

**Query Session**:
The complete lifecycle of one user question, including clarification, evidence, planning, validation, approval, execution, and feedback.
_Avoid_: Chat when referring to one question lifecycle

**Intent**:
The structured interpretation of the requested business result, including entities, metrics, dimensions, filters, time range, and unresolved terms.
_Avoid_: Prompt

**Evidence Bundle**:
The selected catalog facts, semantic definitions, documentation, and verified queries used to support a query plan.
_Avoid_: Context dump, proof

**Query Plan**:
The proposed business interpretation and data path—sources, joins, grain, calculations, and filters—before execution.
_Avoid_: Chain of thought, reasoning trace

**Validation Report**:
The deterministic record of syntax, access, object, relationship, sensitivity, and resource checks performed on a SQL candidate.
_Avoid_: Confidence score, proof of correctness

**Approval**:
A user decision authorizing one exact validated SQL candidate for one bounded execution.
_Avoid_: Confirmation when no execution authorization is implied

**Query Execution**:
One bounded attempt to run an approved SQL candidate against a data source.
_Avoid_: Query when the attempt itself is meant

**Audit Record**:
The durable, privacy-aware history of a query session and every attempted execution.
_Avoid_: Log when referring to the product record

**Abstention**:
An explicit decision not to generate or execute SQL because the request cannot be answered safely or sufficiently grounded.
_Avoid_: Failure
