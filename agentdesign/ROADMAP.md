# Game Localization Agent Workbench Implementation Roadmap

This roadmap covers `agentdesign/`. The initial target serves localization editors working on EN->ZH localization for a Gettext PO subset of Naev: users import resources, issue natural-language tasks, inspect agent evidence lookups, resolve pending items, and export PO files accepted by the game toolchain, followed by terminology maintenance and feedback-driven iteration.

## Foundation and Implementation Order

- Reuses resource adapters, the source-side entity graph, SQLite memory, scoped retrieval, and candidate selection protocols from the research package. Quick verification in the research package uses CSV inputs, while native PO import and round-trip writeback are validated here. [Research Package](../game-localization-agent/README.md) · [Naev Data Notes](../game-localization-agent/docs/NAEV_DATA.md)
- [PR #8](https://github.com/March2424/LLM_Project/pull/8) provides LangGraph review-and-repair, selective revision, and local demos. Product integration unifies model calls on DeepSeek and connects Reviewer queries to the source graph, glossary, and translation memory.
- Main milestones: **Pi & DeepSeek Integration -> Active Evidence Lookup -> Backend Job API & Frontend Delivery -> Glossary Maintenance -> Feedback Iteration**. P0 translation, P1 active lookup, and P2 local job service are documented in [P0](docs/P0.md), [P1](docs/P1.md), and [P2](docs/P2.md). [P3](docs/P3.md) delivers the workbench and native PO round-tripping, [P4](docs/P4.md) delivers glossary maintenance, and [P5](docs/P5.md) delivers feedback replay and policy governance.

## Runtime Split and Model Configuration

Frontend requests enter the Python API. Python + LangGraph manage job state, permissions, snapshots, budgets, commits, and resumption. A server-side Node process runs `@earendil-works/pi-agent-core` for intent parsing and the Reviewer runtime. Intent parsing makes one structured model call through Pi, and Python resolves authorized targets and permissions. Inside Pi, the Reviewer runs a "select tool -> execute -> observe -> decide" loop calling Python domain tools. Pi returns verdicts and tool receipts to LangGraph, which handles commits, versioning, and human-in-the-loop pauses. [Pi Agent Core](https://github.com/earendil-works/pi/tree/main/packages/agent)

All model-backed nodes default to DeepSeek `deepseek-v4.1-flash-1017` across intent parsing, context selection, translation, review, repair, knowledge extraction, and feedback candidate evaluation. Pi uses the same Responses provider, and single-step Python calls share the backend model adapter with role-specific prompts, output schemas, and call budgets.

| Setting | Value |
| --- | --- |
| Protocol | OpenAI-compatible Responses API (`responses.create`) |
| Base URL | `https://tokendance.space/gateway/v1` |
| Model ID | `deepseek-v4.1-flash-1017` |
| Credential | Server environment variable `DEEPSEEK_API_KEY`; sample configs use placeholders |

P0 verifies basic Responses calls before verifying Pi structured outputs, streaming events, and `tool_call -> function_call_output -> continuation`. Where a gateway only returns plain Responses text, the custom provider adapter translates structured tool actions into Pi tool events so the Reviewer loop continues normally. [Pi Custom Provider](https://docs.pi.dev/latest/custom-provider)

| Phase | Deliverable | Acceptance Evidence |
| --- | --- | --- |
| P0 Cloud Integration | M5 entry point with Pi + DeepSeek | Small Naev batch recording DeepSeek selector choices, Pi review verdicts, and translation versions |
| P1 Active Lookup | Pi Reviewer with read-only tools | One case repaired via newly fetched evidence, one insufficient-evidence case escalated to human review |
| P2 Task Service | Intent routing, job state, pause/resume, progress API | Resumes jobs across refreshes/restarts; idempotent keys deduplicate duplicate writes |
| P3 Frontend & PO | Upload, workbench, review, and download flow | Exported PO re-parses and passes Naev / Gettext toolchain checks |
| P4 Glossary Maintenance | Read-only preview, confirmed apply, and rollback | Clear separation of in/out-of-scope, satisfied, locked, and version-conflict outcomes |
| P5 Feedback Iteration | Prompt, Memory, Skill, and Harness candidates with trace replay | Fixed model replaying current vs. candidate policies under identical conditions with metrics and release decisions |

## P0 · Cloud Translation Closed Loop

Entry points, frozen manifest, and item-by-item results are in [P0 Acceptance](docs/P0.md).

- [x] Baseline on the research package and Naev SQLite source graph in an isolated run directory, matching PR #8 interfaces and recording inputs, snapshots, source DB hashes, and dependency versions. Retrieval and commits run locally; model calls go through the DeepSeek Responses gateway.
- [x] Configure the DeepSeek Responses provider, verify single calls via `responses.create(model=..., input=...)`, and integrate Pi Reviewer, logging output schemas, token usage, and failure types.
- [x] Connect M5 `selector` to DeepSeek, producing ordered candidate IDs with bounds validation, mandatory hard-rule preservation, and budget packing; fall back to deterministic ordering on invalid output with logged reasons.
- [x] Run the CLI loop `retrieve -> DeepSeek select -> draft translate -> hard check -> Pi Reviewer -> bounded repair & recheck -> commit` on a fixed sample manifest covering normal lines, placeholder errors, homograph ambiguity, and missing evidence.

**Acceptance.** Preserve sample IDs, candidate pools, actual `ContextPack` manifests, DeepSeek selector choices, Pi review receipts, call records, and translation versions. Failed items record reasons and never enter approved memory.

## P1 · Active Evidence Lookup for Reviewer

Read-only source-graph tools and live cases are verified in [P1 Acceptance](docs/P1.md).

- [x] Register named Reviewer tools in Pi and validate final verdicts (`pass`, `repair`, `needs_human`). Python binds project ID, scope, graph snapshot, and read watermark.
- [x] Connect `search_source_graph` for entity, relation, or resource lookups, returning evidence IDs, versions, provenance, and quotes while logging misses and out-of-scope rejections under a per-item lookup and byte budget.
- [x] Repack `ContextPack` when valid new evidence is found, then repair and re-review; escalate to `needs_human` with reasons on misses, conflicts, or budget exhaustion without repeating identical queries.
- [x] Register `lookup_glossary`, `search_tm`, and `get_character_note` under the shared lookup budget, reading only approved memory visible at the current snapshot watermark.

| Module | Tools / Service Actions | Current Entry Point |
| --- | --- | --- |
| M1 Data | `inspect_resource`, `get_source_occurrence`, `validate_export` | Resource/upload APIs, backend DB reads, PO preview validation; Pi reads authorized source records via `search_source_graph`. |
| M2 Memory | `lookup_glossary`, `search_tm`, `get_character_note` | Read-only Pi Reviewer tools; human approval and commits go through the backend API. |
| M3 Retrieval | `search_source_graph`, `get_evidence` | Read-only Pi tools; `get_evidence` inspects authorized versioned IDs, and the workbench exposes `/evidence`. |
| M4 Selection | `select_context` | LangGraph selector node calling DeepSeek with backend candidate ID validation. |
| M5 Translation & Review | `translate_item`, `check_constraints`, `repair_item` | LangGraph translation, hard-check, repair, and review nodes. |
| M6 Maintenance | `plan_update`, `get_translation_diff`, `apply_update`, `rollback_version` | `/maintenance` API for terminology preview/diff/apply/rollback and translation version rollback. |
| M7 Evaluation | `run_replay_eval`, `compare_configs` | P5 `/policy/candidates/{id}/replay` provides historical trace replay and dual-config comparison. |

Domain tools are registered in [Pi Reviewer](pi/reviewer.mjs). P2 supports pausing on `awaiting_input` and `awaiting_review` and resuming from checkpoints.

**Acceptance.** In homograph disambiguation cases, traces show the exact Pi query, newly retrieved evidence absent from the initial pack, and pre/post-repair diffs; out-of-scope cases escalate to `needs_human` without leaking out-of-scope branch text into model inputs.

## P2 · Intent, Job State, and API

Entry points, conventions, and verification are in [P2 Acceptance](docs/P2.md).

- [x] Support five initial intents (`translate`, `review`, `propose_update`, `explain`, `export`). Structured actions submit intents directly; free-text instructions use one Pi/DeepSeek structured intent pass, with Python resolving authorized resource IDs and requesting clarification when targets or languages are missing/ambiguous.
- [x] Represent multi-step requests as dependent pipeline steps (e.g., `translate -> review -> export`), with explicit API actions for cancel, retry, approve, lock, and rollback.
- [x] Persist job and item states (`queued`, `running`, `awaiting_input`, `awaiting_review`, `completed`, `partial`, `failed`, `cancelled`) in SQLite, marking `partial` when editors accept completed items and close remaining pending items.
- [x] Support LangGraph checkpointing and pause/resume with source/knowledge snapshots, budgets, call ledgers, optimistic version checks, human locks, and `Idempotency-Key` deduplication.
- [x] Provide FastAPI + SQLite + single background worker endpoints for creation, inspection, continuation, cancellation, item review, file downloads, and SSE progress streaming with `Last-Event-ID` recovery.

| Intent | Backend Output |
| --- | --- |
| `translate` | Translation job, passed translations, and `needs_human` items |
| `review` | Per-item issues, evidence, and suggested revisions |
| `propose_update` | Version-bound terminology impact manifest and diff (full apply enabled in P4) |
| `explain` | Natural-language and structured explanation grounded in actual inputs and review receipts |
| `export` | Downloadable approved translation JSON, version validation, and exclusions (native PO delivered in P3) |

**Acceptance.** Verify missing-resource clarification, worker restart recovery on `awaiting_review` jobs, and idempotent approval deduplication, ensuring UI state always reflects authoritative backend state. [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

## P3 · Frontend and Native PO Delivery

Entry points, scope, and verification are in [P3 Acceptance](docs/P3.md).

- [x] Complete PO round-tripping keyed by `(msgctxt, msgid, msgid_plural)` mapped to stable occurrence IDs, preserving plural slots, line breaks, placeholders, game control markers, and non-target entries while surfacing shared-key conflicts for editor resolution.
- [x] Build React + TypeScript views for resources/upload, job workbench (plan, live SSE progress, tool evidence, intermediate outputs), side-by-side review with live hard checks, and delivery validation/downloads.
- [x] Connect all views to the unified job API, displaying processed, exportable, awaiting-review, locked, and failed counts, differentiating recalled candidates from actual `ContextPack` inputs, and reporting exclusion reasons on partial exports.

**Acceptance.** Upload a real Naev PO in the browser, translate selected occurrences, inspect active lookup traces, resolve a `needs_human` item, download the updated PO and report, and validate with `msgfmt --check`. The workbench also supports standalone bidirectional EN<->ZH text jobs; see [Bidirectional Text Tasks](docs/P2.md#bidirectional-text-tasks).

## P4 · Terminology Maintenance and Version Management

Scope and verification are in [P4 Acceptance](docs/P4.md).

- [x] Reuse M6 dependency, scope, and lexical/graph impact discovery to preview terminology changes across old and new scopes (`needs_review`, `no_change`, `out_of_scope`, `locked`, `insufficient_evidence`) without mutating published terms or translations.
- [x] Re-verify bound knowledge/translation versions and human locks on apply, skipping already-satisfied or out-of-scope entries and running bounded P1 re-review only on affected items.
- [x] Provide UI/API endpoints for preview, apply, per-item call/version tracking, and append-only rollback with full audit history.

**Acceptance.** Cover one item needing update, one already satisfied, one out of scope, and one locked item; verify unchanged DB state across preview, expected version bump on apply, stale-plan rejection on concurrent edits, and append-only rollback recovery.

## P5 · Feedback-Driven Improvement and Trace Replay

Keep model weights fixed and improve downstream behavior by updating **Prompt, Memory, Skill, and Harness** through the loop: `collect feedback -> identify recurring failures/successes -> author candidate changes -> replay historical traces -> verify on isolated validation cases -> publish or retain`.

See [P5 Acceptance](docs/P5.md) for endpoints, scope, and test coverage.

| Updatable Component | How Feedback Becomes an Executable Change |
| --- | --- |
| **Prompt & Response Templates** | Add verified instructions to role prompts (`reviewer_source`), adjust escalation templates (`{reason}`, `{occurrence_id}`), and refine user-facing summaries while preserving programmatic hard rules. |
| **Memory** | Save approved terms, character notes, and project facts with provenance, scope, and version; single edits enter feedback/TM candidates while project-wide updates trigger P4 invalidation rules. |
| **Skill** | Codify repeatable investigation procedures with triggers, inputs, tool steps, expected artifacts, and escalation rules (e.g., homograph disambiguation -> scoped graph lookup -> glossary check -> repair & recheck). |
| **Harness** | Tune tool interfaces, query expansion alias tables, result limits (`1` or `2`), hop limits, ranking, and soft budgets while preserving snapshot and scope enforcement. |

- [x] Link P2+ human edits and reasons to job items, snapshots, and policy releases, reusing recorded model calls, Pi tool receipts, `ContextPack` payloads, and review verdicts.
- [x] Support both **record replay** (reusing historical tool/review receipts with updated templates and hard checks) and **strategy replay** (re-running scoped graph lookups and optionally first-pass Pi review in temporary SQLite clones).
- [x] Isolate feedback cases from validation cases by occurrence ID and source file, reporting evidence hits, gap resolution, scope violations, hard-check failures, escalations, and call/token usage.
- [x] Track candidate component versions, per-case diffs, publish/retain gates, and append-only rollbacks; published policies freeze onto newly created jobs. [Demystifying Evals for AI Agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
- [ ] Run live gateway strategy comparisons for first-pass Pi review on independent validation cases and expand retrieval ranking / skill coverage.

**Acceptance.** Compare active vs. candidate policies on historical traces with a fixed model, including at least one query-expansion/recall rerun and one template/check record replay, auditing per-item diffs, failures, scope isolation, human locks, and hard constraints.
