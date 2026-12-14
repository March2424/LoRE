# Game Localization Agent Frontend Functional Design

> **Scope**: Focuses on frontend functional architecture, editorial workflows, human-in-the-loop interactions, and the self-improvement (RSI) loop. Visual tokens and CSS rules are specified separately in [UI.md](UI.md).

---

## 1. Functional Areas

The frontend organizes the single-page application into five dedicated workspaces plus a global command composer:

1. **Projects & Resources**: Multi-project switching, file import & column mapping, resource filtering, and model profile configuration/probing.
2. **Graph & Memory Center**: Batched knowledge-graph extraction, local subgraph explorer, memory store (glossary, character notes, translation memory) review/approval, and terminology maintenance.
3. **Translation Launch & Workbench**: Dual-channel launch (UI selection + natural-language chat), live SSE progress tracking, structured clarification, and pause/resume with updated requirements.
4. **Human Review & Delivery Center**: Side-by-side editing of `needs_human` items, transparent agent lookup traces, version locking/rollback, pre-export validation, and native-format delivery.
5. **Agent Evolution (RSI)**: Edit-feedback capture, recurring pattern aggregation, controlled policy candidate editing, isolated sandbox replay, release gates, and rollback.

---

## 2. Module 1: Projects, Imports, and Models

### 2.1 Projects and Model Profiles

- **Multi-project workspace (supported)**: Create isolated projects (`name`, `source_lang`, `target_lang` for EN<->ZH) or switch to the built-in Naev demo workspace; each project maintains separate file versions, graph snapshots, memory, and translation history.
- **Model profiles & role binding (supported)**: Register OpenAI-compatible profiles (`name`, `model`, `base_url`, `timeout_seconds`, `api_key_env`) and bind six pipeline roles per project (graph extractor, context selector, translator, reviewer, repairer, intent parser), each testable via **"Probe"**.
- **Backend boundary**: Raw API keys are configured in server environment variables rather than persisted via UI forms; model bindings freeze onto jobs at creation time.

### 2.2 File Import and Diff Preview

- **Supported formats (supported)**: CSV, XLSX, and UTF-8 PO up to 16 MB / 100k rows (plus dedicated Simplified Chinese PO uploads in the Naev demo).
- **Column mapping & import preview (supported)**: Configure sheet, ID column, source column, preserved target column (for export only, never leaked to models), and metadata columns (`document`, `scene`, `block`, `branch_id`, `phase_id`, `speaker_id`, `addressee_id`, `topic_id`, `requirements`). Preview reports added, modified, unchanged, removed, and skipped rows before commit and notes invalidation of dependent memory/graph items.
- **Backend boundary**: Column headers/sheets are inspected client-side in the browser before submitting mapping options to the backend.

### 2.3 Resource Catalog and Selection

- **Occurrence-level display (supported)**: Identical source strings in different files, lines, or branches remain distinct occurrences with path, line/location, plural info, and metadata.
- **Search, selection & batching (supported)**: Filter by file and search query; launch single jobs (up to 64 items for custom projects, 12 for Naev) or switch to **automatic sequential batch translation** with configurable batch size and optional per-batch call limit.

---

## 3. Module 2: Graph Construction and Memory Visualization

### 3.1 Batched Graph Building

- **Budgeted build controls (supported)**: Toggle LLM entity/relation extraction (off = structural snapshot with 0 calls), full rebuild vs. incremental build, batch size, optional `max_calls`, and per-batch input/output token limits, with clear batch-count warnings if a cap is smaller than pending batches.
- **Progress & resume (supported)**: Displays completed/total batches, extracted entities/relations, rejected entries, and retry from the failed batch checkpoint.

### 3.2 Graph Explorer

- **Local subgraph browser (supported)**: Query by snapshot version, keyword, node ID, or `branch_id` to inspect entity and occurrence nodes, relation edges, validity status, and verbatim source quotes with file/line provenance.
- **Backend boundary**: Read-only graph exploration returning paginated local subgraphs; full-graph aggregate statistics are not exposed as a single endpoint.

### 3.3 Memory Store and Maintenance

- **Project memory (supported)**: Displays **Approved** and **Pending Drafts** across glossary terms (requiring verbatim source quotes and mandatory flag), speaker notes, and verified TM examples, with approve and retire actions.
- **Terminology maintenance sandbox (Naev demo)**: Add or update term rules scoped by items, files, or branches, run **Impact Preview** (`needs_review`, `no_change`, `out_of_scope`, `locked`, `insufficient_evidence`, highlighting cascade hits), apply bounded revision jobs, and execute append-only rollbacks.

---

## 4. Module 3: Dual-Channel Launch and Human-AI Collaboration

### 4.1 Selection + Chat Command Composer

- **Form & selection launch (supported)**: Select items to run "Translate & Export", "Translate Only", or "Review Only" with optional editorial requirements and call limit.
- **Agent chat composer (supported)**: Issue natural-language instructions bound to selected items or files (e.g., translation, consistency review, why-explanation, terminology preview); parses structured intent plans (`translate -> export`) in single-turn task mode.
- **Standalone quick text translation (supported)**: Translate pasted EN<->ZH snippets with hard checks, manual edits, and JSON export isolated from project stores.

### 4.2 Clarification and Mid-Run Intervention

- **Structured clarification forms (supported)**: On `awaiting_input`, dynamically renders controls for missing intents, ambiguous resource disambiguation (showing source text and file/location), or term pairs, resuming seamlessly via `/continue`.
- **Pause, update requirements & safe retry (supported)**: Pause cleanly after the active item/batch, inject updated requirements for remaining items via `/resume`, cancel anytime, or explicitly confirm duplicate-call risk before retrying uncertain-outcome requests.

### 4.3 Transparent Review ("Glass Box") and Focused Workbench

- **Provenance & lookup inspector (supported)**: Compares candidate pools against actual `ContextPack` inputs (marking mandatory terms vs. soft evidence), displays Pi Reviewer tool queries, retrieved snippets, blocked cross-branch hits, and chronological review/repair verdicts.
- **Review workspace (supported)**: Supports filtering actionable items, **"Deliver Passed Items"** (`accept-partial`), side-by-side editing with live advisory hard-check/term indicators, individual or bulk approval modals, translation deletion, version **Lock / Unlock**, **Rollback**, and **"Why this translation?"** explanations.

### 4.4 Export Validation and Native-Format Delivery

- **Pre-export checks & conflict resolution (supported)**: Displays exportable counts, exclusion reasons, and format/compile checks (`msgfmt --check`); prompts resolution for shared-key PO conflicts and preserves non-target sheets, formulas, columns, headers, and comments across CSV, XLSX, and PO exports.

---

## 5. Module 4: Agent Self-Improvement (RSI) Loop

Improves downstream behavior **without modifying base model weights** via feedback collection -> pattern clustering -> controlled candidate editing -> isolated sandbox replay -> gated release & rollback.

### 5.1 Feedback Capture

- Collects optional edit reasons and categories alongside human approvals, plus standalone issue reports and entity-alias corrections (`query -> canonical`) on processed items.

### 5.2 Pattern Clustering and Four-Dimensional Candidate Editor

- Surfaces recurring failure patterns (such as repeated entity alias misses) and edits bounded candidates across:
  1. **Prompt & handoff templates** (`reviewer_source` additions and escalation templates with `{reason}`).
  2. **Tool harness** (entity alias expansion maps and `1`/`2` result cap).
  3. **Lookup skill triggers** (`ambiguity`, `missing_evidence`, `terminology`, `context`).
  4. **Staged P4 term previews** for sandbox testing before formal publication.

### 5.3 Isolated Sandbox Replay (Leakage Prevention)

- Separates **Feedback Cases** from **Validation Cases** (blocking selection of overlapping occurrences, source files, or standalone texts, up to 8 cases per run).
- Runs **Record Replay** (zero LLM calls; verifies templates and hard checks) and **Strategy Replay** (re-runs scoped graph lookups and optional live first-pass Pi review in temporary SQLite clones), reporting evidence hit rates, gap resolution, scope violations, hard-check issues, escalations, calls, tokens, and latency.

### 5.4 Release Gate and Rollback

- Enforces all checklist gates (passing record replays, strategy replays, observed evidence-gap gains, live review verdicts where applicable, and approved staged terms) before **"Publish"**, supports **"Retain Current Policy"**, binds active policy versions onto new jobs, and provides append-only **"Rollback"**.

---

## 6. Frontend vs. Backend Capability Summary

| Domain | Supported in V1 Workbench | Current Backend Boundaries |
| --- | --- | --- |
| **Projects & Models** | Multi-project creation, 6-role binding, live connectivity/tool probing | Secrets reside in server env vars; no per-job ad-hoc model overrides |
| **Files & Resources** | CSV/XLSX/PO upload, column mapping, import preview, occurrence view, batching | Sheet/header parsing runs client-side; resource filtering uses file and search query |
| **Graph & Memory** | Budgeted incremental/full builds, resume, local graph browser, memory drafts/approval/retire, Naev term preview/rollback | Graph is read-only; P4 cascade preview is scoped to Naev demo; auto-translation writes TM rather than term drafts |
| **Translation & HITL** | Selection + NL launch, single-turn intent parsing, structured clarification, pause/resume, provenance drawer, bulk/single review, lock/rollback, deletion, fidelity export | Single-turn task model (no multi-turn chat history); NL target names require exact matches |
| **Agent Evolution (RSI)** | Inline edit feedback, alias tagging, pattern grouping, 4D candidate editing, isolated dual-mode replay, gated publish & rollback | Covers policy/tool/prompt/memory evolution only (no weight training); validation samples and candidate edits are user-selected |
