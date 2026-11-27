# Stage 4 Five-Axis Review

## Scope

Review of the typed workflow, Strands graph, Claude/Bedrock provider boundary, strict model
outputs, deterministic validation handoff, user-safe explanation, and recorded replays.

## 1. Product and workflow correctness

- The fixed order remains Understand → Retrieve → Plan → Validate → Explain → Await approval.
- Answerable orchestration executes exactly `understand`, `retrieve_plan`,
  `generate_candidate`, and `validate_explain`.
- Clarification and abstention stop before retrieval; clarification resume re-enters the same
  graph without rewriting prior exchanges.
- No graph node, service method, or provider tool can execute business SQL.

Result: pass; no unresolved required findings.

## 2. Trust and safety invariants

- Strict Pydantic contracts reject unknown fields, including hidden `reasoning` fields.
- SQL candidates remain immutable and bound to source, catalog, semantic, policy, evidence,
  and plan versions.
- Only a matching passed deterministic Validation Report reaches `awaiting_approval`.
- Strands receives no database or execution tools, and the graph has a four-node execution cap.
- Unexpected node failures are sanitized before Strands can log their original message.

Result: pass; the stale-snapshot and pre-log sanitization findings discovered during review were
fixed and covered by regression tests.

## 3. Architecture and replaceability

- Domain and application ports contain no Strands, Bedrock, boto, FastAPI, or database SDK types.
- Claude/Bedrock is isolated behind `ModelProvider`; deterministic validation remains behind
  `CandidateValidator`.
- The Strands graph delegates every transition to `WorkflowService`, so framework orchestration
  cannot manufacture state or bypass domain transition checks.
- A fresh graph and fresh model agent are created per invocation to avoid shared conversational
  state and unsafe concurrent mutation.

Result: pass; no unresolved required findings.

## 4. Tests and evaluation evidence

- `make check`: 137 tests passed with 90.15% total backend coverage.
- Recorded clarification/abstention correctness: 2/2 current relevant replay cases, 100%.
- Recorded answerable, clarification, abstention, and sanitized provider-error paths pass offline.
- Focused graph tests cover full traversal, early stop, clarification resume, late provider
  failure, stale-snapshot prevention, and exception-message log sanitization.
- Ruff, formatting, strict mypy, evaluation smoke, frontend lint/build, and Astryx checks pass
  without failures.

Result: pass; no unresolved required findings.

## 5. Operations, privacy, and dependency health

- Model calls are bounded to two cycles/model calls; graph execution is bounded to four nodes,
  120 seconds total, and 90 seconds per node.
- Provider output and failures are normalized; full provider payloads are never returned or logged.
- Retrieved excerpts are labeled untrusted and raw result rows or credentials are never supplied.
- Python and npm audits report no known dependency vulnerabilities.
- Live Bedrock quality remains release-candidate evidence and is not represented by offline replays.

Result: pass; no unresolved required findings.

## Review conclusion

Stage 4 satisfies its local implementation and verification criteria. Merge readiness still
requires the remote pull-request CI gate to pass.
