# CSV-first functional implementation plan

## Baseline and release boundary

Local redesign checkpoint `e8087ee`, branch `codex/google-stitch-redesign`. This functional audit follows the screen inventory in IMPLEMENTATION_PLAN.md and the approval, retention and scope rules in CONSTRAINTS.md, docs/product-spec.md and docs/security-model.md. PostgreSQL application metadata is supported infrastructure. External analytical database connections and the standalone demo are deferred. Preserve archived Stitch references.

## Audit before changes

| Surface / owning code | Existing working behavior | Missing capability or risk |
| --- | --- | --- |
| Landing, embedded demo, source provider previews | Client-side navigation, demo tabs, copy and onboarding work. Demo values and provider artwork are deliberately illustrative. | Demo revenue is hardcoded and must never appear in actual analyses. External provider controls are disabled with an explanation. |
| Source onboarding, Data sources, useCsvJourney | Upload, structural review, add another CSV before approval, confirm joins, inspect catalog and delete a whole collection call FastAPI. | The client holds one selected collection in React. Refresh loses it; backend has multiple IDs but lacks a collection index. First table uses the compatibility name uploaded_data. Rename, remove one table, replace and batch import need explicit commands. |
| LocalCsvFileStore and CSV routes | Stream with byte limits, private workspace directory, generated upload ID, size and digest, strict column count and unique headers. | Comma-only structural validation can mistake a delimited record for one field; adapter sniffs independently. Errors lack row locations. No configurable import row cap, encoding selection, bounded pre-import sample or content-duplicate check within a collection. |
| CsvSourceService and metadata | Versioned catalogs, user approval, per-collection mutation locks, optimistic durable snapshots, hash verification and PostgreSQL restart path. | Rebuilding all relations for each file scales poorly. Active revisions must never be overwritten in place. A failed catalog change must leave the approved source available. Workspace ID is a local namespace; no end-user authentication. |
| Schema Explorer | Catalog/refresh, table inspector, field types, real approved previews and navigable ERD. | Proposals derive from matching names/types. Overlap, uniqueness, referential coverage, manual edges, accurate null profiles and user rejection metadata require implementation. Nullable type metadata is not observed null count. |
| DuckDB, validator, executor | Local CSV views, per-source worker, allowed files, locked configuration, parsed SQL, timeout, row cap, validated fingerprint and one-use approval. | Add explicit memory and spill controls. Verify supported CTE/window shapes through validation and execution. Avoid pooling across workspaces. CPU, storage and concurrent source quotas need measurement. |
| AI Analysis, semantic YAML, workflow services | Reviewed revenue and joined revenue templates, validation, exact approval, bounded rows, chart and deterministic observations. | Familiar demo questions can mask narrow schema coverage. Follow-ups currently submit new questions. Extend grounding against arbitrary schemas, persist context, clarify ambiguous joins and separate deterministic tests from live-provider evaluation. |
| SQL Studio | CodeMirror, schema completion, SQL formatting, history import, validation, explain, actual execution, export, edit review and optional Bedrock suggestions. | Local tools are limited to reviewed shapes. Bound recursive CTE/window plans, check schema drift and compare four-table results to an independent oracle. |
| Query History | Workspace-scoped projection, filters/search, SQL/source provenance, duration and bounded historical rows; reruns validate source and require approval. | Volatile rows expire on restart. Store visualization settings where meaningful. Verify changed/replaced source behavior; never automatically bind by filename. |
| Saved Insights | Independent snapshots, chart settings, explicit limited retention, reopen, rename, delete, export, refresh with approval. | Observations are deterministic. Verify post-replacement history and refresh identity. Local memory store is not durable. |
| Settings and shared shell | Effective runtime options, persistent browser layout preference, working navigation and recovery. | Limits are server-owned. Source picker currently has just one option. Legacy onboarding and illustrative landing components coexist with routed Stitch screens; App.tsx is authoritative. |
| Infrastructure and tests | FastAPI, DuckDB, SQLGlot, Strands, PostgreSQL metadata, React and Playwright. Existing tests cover safety/approval races, restart, analysis, joins and UI states. | Aggregate success counts do not prove numerical correctness on unfamiliar data. Include known-value fixtures, malformed records, concurrency and scale. Do not count mocks or replay as live provider evidence. |

## Ordered delivery gates

1. **CSV ingestion and collection management.** Preserve existing single-table SQL and upload IDs. Validate the entire input consistently, bound file size/row count/engine resources, preserve ambiguous currency and dates as text, diagnose malformed records and duplicates. Review a bounded sample before import. Support listing and selecting collections, stable logical tables, versioned rename, safe replacement and individual removal. Compare candidate revision before commit, invalidate old approvals, preserve history and clean up failed candidates. Accept only with API, restart and browser tests covering single/multiple files, stale edits, cross-workspace isolation, bad uploads and independently computed multi-table totals. Keep DuckDB behind the existing DataSource port.
2. **Schema and relationship evidence.** Depends on stable table identity. Compute row/null/distinct metadata within resource budgets. Surface candidate versus confirmed keys, overlap, ambiguity, manual definition and rejection in the ERD. Test against related, unrelated and ambiguous fixtures.
3. **Grounded analysis and Studio.** Depends on reviewed relationships. Expand question planning, explicit follow-up context, provider fallback and deterministic SQL safety for single and multi-table requests. Compare SQL results, charts and interpretations to independent expected values. Test no-execution outcomes for missing fields and ambiguous paths. Use a separately authorized/configured live model for controlled evaluation when available.
4. **History, insights and release verification.** Verify saved/expired rows, exact dataset version, chart settings, re-execution and original ownership across restart and source changes. Exercise all fifteen user journeys in the objective; run the full repository gates, accessibility and performance tests. Record which provider paths used actual credentials. Public demo and external connectors stay deferred.

## Verification record

Phase 1 verified locally. CSV import now shares the delimiter decision with DuckDB, retains file metadata and stable logical IDs, exposes a bounded staged preview, and requires fresh catalog review on mutation. The collection picker uses the local workspace namespace. A legacy reader restores previously approved catalogs using their original inference settings.

- The four-table fixture returned regional revenue of North 21 and South 18 through SQL Studio validation, approval and execution. A generated 50,000-row file returned running totals of 149988, 299979, 449973 and 599970 for its final four entries through a nonrecursive CTE and window aggregate.
- The PostgreSQL restart test recovered the replaced UTF-16 semicolon file, its stable logical ID, new upload ID, row count and catalog version, then executed the approved analysis. Concurrent renames against one revision produced one success and one conflict. Malformed replacement preserved the old catalog and duplicate content left no extra file.
- The full repository check passed with 27 browser tests, including partial batch recovery and rename, replace and remove through the UI. Subsequent targeted backend lint, type and API/PostgreSQL checks passed with 235 tests and 91.10% coverage. The dependency audit reported one moderate npm advisory for css-what, below the repository's high-severity threshold.
- PostgreSQL stores application metadata for the CSV release.

## Relationship and analysis verification

- Schema Explorer returns actual row counts and bounded column profiles. Catalog revisions store candidate key overlap, observed uniqueness and explicit manual mappings. API and browser tests cover selecting, rejecting and approving mappings.
- Approved CSV collections support local aggregate questions with unambiguous fields and joins. A real four-table upload answered a quantity question with North 7 and South 3. Regrouping the same measure returned Notebook 4 and Pen 6 after fresh approval. Replacing a table blocked insight refresh and preserved its historical preview.
- AI Analysis exposes optional Strands/Bedrock assistance when configured. The deterministic provider-contract test verified schema-only input, explicit opt-in and approval before execution. No Bedrock model or local AWS profile was configured for a live evaluation.
- Query History stores visualization settings on the completed execution revision. Reopening the history entry restores the chosen presentation when result rows are available.

## Release acceptance evidence

| Required journey | Verification |
| --- | --- |
| 1. Open the app | Playwright landing, app navigation and responsive workspace tests. |
| 2–3. Upload, inspect and approve | Playwright single and batch imports, sample preview and partial failure recovery. API tests cover stale and competing revisions. |
| 4. Explore schema and relationships | Browser ERD, column statistics, manual mapping and rejection. Difficult fixture tests independently check disjoint sources, null counts and ambiguous paths. |
| 5–8. Ask, generate, validate and execute | Synthetic single- and four-table HTTP flows verify exact totals. Browser tests cover declined approval, unsupported questions and real joins. SQL Studio exercises a window aggregate over a nonrecursive CTE. |
| 9–10. Read charts, tables and grounded observations | Browser coverage checks real result rows and signed chart labels. Observations require a complete, unambiguous returned comparison. |
| 11. Refine in Studio | Playwright covers schema-aware editing, formatting, assistant changes, validation, approved execution, export and recovery. |
| 12. Reopen history | Browser rerun, search and filter flows exercise real sessions. PostgreSQL restart checks stored presentation and result metadata after live rows expire. |
| 13–14. Save, reopen, refresh and export | API and browser tests cover preview snapshots, independent retention after history deletion, reviewed refresh, export and source replacement conflicts. |
| 15. Recover from errors | API and browser cases cover partial batches, invalid queries, unavailable sources, stale versions and failed result retrieval. |

The focused 50,000-row import and query test took 0.06 seconds in the local test process. This measures one fixture on this machine. Deployment throughput and concurrent-user capacity were outside that measurement. The local browser selects a collection within its workspace namespace. External analytics connections and the standalone demo remain deferred.

Final local gate `make check` passed on the Google Stitch redesign branch: 239 Python tests including PostgreSQL contracts, 90.74% coverage, and 28 Playwright tests. Lint, type checks, production build, Astryx checks, link checks and dependency thresholds passed. The audit listed one moderate npm advisory for `css-what`. Live Bedrock was outside this run because the environment had no configured model or AWS profile.

## Configurable AI providers

The existing model port already abstracts structured prediction. The CSV planner and Studio each constructed Bedrock directly, while Settings and the composer exposed its name. The existing deterministic planner and approval flow remain the authority for local aggregate queries and every execution.

LiteLLM supports all eight requested services, but the existing application has a model port and already uses HTTPX in tests. Use direct official endpoints with a common bounded HTTP transport, a shared chat-compatible payload, and native Anthropic and Ollama payloads. HTTPX moves into runtime dependencies. Keep model discovery and compatibility probes separate so listing a model never implies its output is compatible. See https://docs.litellm.ai/docs/providers.

1. Implement direct transports, structured validation, safe errors and offline fixtures for each provider.
2. Connect one configured provider to Analysis and Studio. Add local credential controls, model discovery and a bounded test in AI Providers settings. Hosted activation requires an authenticated credential design before enabling it.
3. Verify switching without data changes, grounded interpretation, follow-ups, screenshots, full quality gates and separately authorized live smoke instructions.

### Provider implementation and verification

| Connector | API transport | Automated evidence | Live |
| --- | --- | --- | --- |
| OpenAI | Chat completions and model list | Mock payload, discovery, usage and typed response | Deferred |
| Anthropic | Messages with a typed tool and model list | Mock payload, discovery, usage and typed response | Deferred |
| Google Gemini | Native JSON inference and native model discovery | Mock payload, capability filtering, pagination, usage and typed response | Live discovery and CSV workflow acceptance passed with gemini-3.5-flash |
| Groq | Chat completions and model list | Mock payload, discovery, usage and typed response | Deferred |
| OpenRouter | Chat completions with routing fallback disabled | Mock payload, capability filtering, usage and typed response | Public model discovery passed. Live inference deferred |
| Mistral AI | Chat completions and model list | Mock payload, discovery, usage and typed response | Deferred |
| DeepSeek | Chat completions and model list | Mock payload, discovery, usage, typed response and same-provider retry | Deferred |
| Ollama | Native chat and installed model list | Mock payload and redacted local settings browser flow | Passed with Ollama 0.40.22 and qwen2.5-coder:3b |

Current acceptance scope, agreed 2026-12-12, covers live Gemini and the completed Ollama run. The other cloud providers remain available with automated coverage. Their live inference tests are deferred.

Local profile isolation is process-scoped. Dialog entries are ephemeral. The optional environment profile restores on restart. A browser reload preserves process-local selections. Hosted credential features remain disabled pending authentication and isolated credential storage. Model listing is discovery. The explicit test checks that a model can return the required structure. Existing progress streaming remains independent of provider inference. SQL and chart values stay subject to the existing deterministic controls.

Backend changes cover `adapters/http_models.py`, the shared CSV schema planner, the local settings registry and routes, the session and Studio handlers, and `application/result_interpretation.py`. Frontend changes cover the workspace settings, prompts, Studio assistant, and AI interpretation. The live probe is `scripts/check_ai_provider.py`. Tests exercise all eight transports through mocked HTTP, profile switching and secret exclusion through FastAPI, and provider settings through Playwright.

Provider badges use eight locally bundled PNGs from [Lobe Icons](https://github.com/lobehub/lobe-icons), pinned to 2.13.0, with its license included. Rendering Settings makes no external asset requests.

The full provider regression gate passed 251 API/backend tests and 29 browser tests. A follow-up added the explicit connection-probe and production-blocking test, bringing the backend suite to 252 tests and 90.54% coverage. The refreshed provider dialog browser test passed after the branded layout changes. The default installation was exercised in an isolated environment with neither Strands nor boto3 installed. The preserved adapter can be installed with the optional `strands` extra and is still covered by the developer suite.

No paid requests or live cloud inference ran. A separate local run used Ollama 0.40.22 with qwen2.5-coder:3b. It verified installed-model discovery, typed connection probing, one-CSV totals (North 37, South 6.5, West 9.5), four-CSV totals (North 21, South 18), and structured interpretation plus Studio explanation and SQL correction. The corrected SQL passed validation and required separate approval. An underspecified multi-table question initially triggered clarification or abstention. The acceptance case names the measure, grouping column, and join path in plain language. The complete run reported 1,235 input and 271 output tokens. Cloud compatibility remains provider- and model-specific and requires an authorized live run. The acceptance script is `scripts/check_ai_workflow.py`.

OpenRouter public discovery returned 382 text model IDs advertising structured response support in the live check. Discovery needs no key and sends no credentials. Runtime settings require an explicit model ID and reject the automatic router or a preset. The connection test remains the capability check for the specific model and key used for inference.

The discovery update passed the full local `make check` gate with 253 backend tests, 90.55% coverage, and 29 browser tests. A direct run through the local Settings API reached the live OpenRouter catalog, returned the filtered list, and left the selected provider unset.

Gemini discovery uses the native Models API. An offline transport test verifies pagination across an opaque cursor, header-only authentication, and exclusion of embedding-only models. The discovery update passed 254 backend tests at 90.51% coverage. A subsequent live metadata request through the local Settings API returned 51 models, including the configured `gemini-3.5-flash`. It used the existing server-side configuration and generated no content.

Anthropic discovery now follows cursor-paginated model listings. It shares Gemini's bounded discovery loop. Offline cases verify that models on later pages appear in Settings and repeated cursors fail visibly. The backend gate passed 256 tests at 90.53% coverage. Live Anthropic discovery and inference still require the user's configured credential.

Connection tests now show reported input and output tokens. Editing the configuration clears the prior test result. The full local gate passed with 256 backend tests (90.53% coverage) and 29 browser tests, including the test result and edit interaction. Cloud inference acceptance awaits a locally configured model and key, plus approval for the potentially billable run.

After a rejected Gemini probe, Gemini inference moved to Google's native `generateContent` JSON mode. The settings probe is verified through the real API route with a mocked HTTP response. Transport tests verify header authentication, token accounting and redacted invalid-key errors. The user subsequently reported a successful structured probe with `gemini-3.5-flash` and 100 input and 112 output tokens. During the interactive local CSV test, the selected Gemini provider generated the income filter. Deterministic validation passed, and the query executed after approval with the configured result cap.

On 2026-12-12, the authorized live acceptance run used the saved `gemini-3.5-flash` profile and synthetic fixtures in a separate local workspace. Single-CSV totals were North 37, South 6.5 and West 9.5. The four-CSV join returned North 21 and South 18. The structured interpretation reported 37 as the maximum. SQL Studio returned an explanation, then its correction passed validation and returned the exact single-CSV totals after separate approval. The provider counters increased by 1,226 input tokens and 1,667 output tokens. The synthetic sources were deleted after the run.

The full `make check` gate passed with 260 backend tests at 90.52% coverage and 29 browser tests. The dependency audit reported one moderate npm advisory. Browser regressions use mocked provider model lists and probe responses. The Settings browser test captures the AI Providers panel and configuration dialog using a test profile. The [provider architecture and live acceptance commands](docs/architecture.md#configurable-ai-providers) describe the environment setup and credential boundaries.

The acceptance script now checks the exact data returned by a Studio correction after a separate approval. An offline run through the real application API with a mocked provider verified single-CSV and four-CSV totals, interpretation, Studio explanation and the corrected totals. This run made no provider requests.

The browser regression now switches the default from an Ollama fixture profile to an OpenAI fixture profile in Settings and checks that the active CSV catalog, query history, and saved insight record match their state before the switch. Both the Settings and saved-insight browser tests passed. This check uses the local configuration API without provider inference.

The multi-CSV regression also checks the same switch against a catalog with an approved relationship. The complete catalog, including the approved relationship ID, matched after the switch. All three multi-CSV browser tests passed.

The acceptance script supports the profile already saved in the running local API through `--local-profile PROVIDER MODEL`. A mocked run verified profile mismatch rejection before inference, all five expected model operations and cleanup of the staged test sources.
