# Project Backend · Import, Graph Building, Memory, and Delivery

These endpoints share SQLite, job orchestration, and Pi Reviewer with the Naev workspace. Each project maintains isolated language directions, source versions, graph snapshots, and approved memory. Access the browser workbench at `/` and interactive API docs at `/docs`. Most write endpoints require `Idempotency-Key` so retries safely replay saved receipts.

Run `.venv/bin/python run_api.py --projects-only` to start with an empty project library (add `--offline` for mock fixtures). By default, `run_api.py` also loads the frozen Naev snapshot alongside custom projects.

## Files and Source Graph

CSV imports follow the four-column contract shown in [flare_entity_input_v0.2.csv](../flare_entity_input_v0.2.csv):

```csv
id,source_text,text_type,context
example_01,Antlion,enemy_name,
example_02,Antlion Nest,location_name,
```

`id` must be unique and stable within a project file (distinct occurrences of identical source strings use distinct IDs). CSV and XLSX imports support mapping `document`, `scene`, `block`, `branch_id`, `phase_id`, `speaker_id`, `addressee_id`, `topic_id`, `requirements`, and an optional preserved target column (`options={"sheet":"Dialog","id_column":"Key","source_column":"English","target_column":"Chinese","columns":{"branch_id":"Route"}}`); preserved target columns are used solely for round-trip export and never leaked to translation models. PO imports extract `msgid` and `msgid_plural` while preserving `msgctxt`, entry positions, and references.

| Endpoint | Operation |
| --- | --- |
| `POST /projects` | Creates a project with `name`, `source_lang`, and `target_lang` (`en` or `zh`) and empty initial approved memory |
| `POST /projects/{id}/imports?filename=...` | Uploads CSV, XLSX, or UTF-8 PO bytes with optional `options` mapping JSON; `preview=true` reports added, modified, removed, and skipped rows |
| `GET /projects/{id}/resources` · `GET /projects/{id}/imports` | Lists current resources and import history; re-uploading compares source versions and identical uploads reuse active imports |
| `POST /projects/{id}/graph/build` | Enqueues graph extraction with `batch_size`, `max_calls`, `max_input_tokens`, and `max_output_tokens` |
| `GET /jobs/{job_id}` | Inspects build batches, failures, and published snapshots; resume failed batches via `/retry` |
| `GET /projects/{id}/graph` | Queries versioned local subgraphs by `snapshot_id`, `node_id`, `query`, or `branch_id`, returning nodes/edges with quotes and validity status |

Graph construction creates project-isolated occurrence nodes and reuses `AutoGraphBuilder`, persisting verbatim quotes and programmatic verification status. By default only unextracted source versions are processed, preserving completed batches on interruption and supporting `extract:false` for structural snapshots.

## Models, Translation, and Memory

- `POST /model-profiles` registers OpenAI Responses/Chat Completions-compatible profiles (`name`, `model`, `base_url`, optional `api_key_env`, `timeout_seconds`), defaulting to DeepSeek (`DEEPSEEK_API_KEY`) or environment variables `WORKBENCH_MODEL_<NAME>_URL` / `WORKBENCH_MODEL_<NAME>_KEY`. The API stores only variable names, never raw secrets.
- `PUT /projects/{id}/model-roles` binds profiles to `extractor`, `selector`, `translator`, `reviewer`, `repairer`, and `intent`, frozen onto jobs at creation time. `POST /model-profiles/{profile_id}/probe` tests live connectivity and tool-calling capability.
- `POST /jobs` accepts `selection.project`, target IDs, and optional `max_calls`. Large files use `POST /projects/{id}/translation-batches` (`file` or `targets`, `batch_size`, `max_calls_per_batch`), where subsequent batches read newly approved TM after prior batches finish or accept partial delivery.
- `/jobs/{id}/pause` pauses cleanly after the current item/batch, and `/resume` resumes with optional updated `requirements` for unstarted items.
- `GET /projects/{id}/memory` lists approved items and pending drafts. Approved translations append to project TM; glossary terms (with source quotes) and character notes (bound to known speakers) can be drafted via `/memory/drafts`, approved via `/memory/{record_id}/{version}/approve`, or retired via `/retire`.
- `GET /jobs/{job_id}/items/{step}/{occurrence_id}/evidence` exposes candidate pools, actual inputs, active lookups, and review traces. Downstream batches record TM dependency versions, and modifying or removing source entries invalidates dependent evidence and memory.

## Delivery

"Delete All Project Translations" in the workbench and "Delete Selected Translations" in Agent Chat call `POST /projects/{id}/translations/delete` (first with `preview=true`, then confirming with `expected_token`). Deletion clears target translation versions, pending review drafts, and recoverable versions while retiring associated TM and dependent memory; original imports, standalone glossary/notes, source graphs, and audit trails remain intact. Locked entries are skipped, and active (`queued`/`running`/`paused`) project translation jobs block deletion.

`GET /projects/{id}/imports/{import_id}/export` writes valid approved translations back into the original format (alongside `/export/report` for exclusions): XLSX preserves other sheets and formulas, CSV preserves non-target columns, and project PO files preserve entries, contexts, references, and target plural slots, running `msgfmt --check` when Gettext is installed and excluding conflicting shared Chinese plural slots while preserving original text.

## Verification

- Offline CSV parsing verified across 4,416 rows with zero graph-extraction model calls.
- [Offline integration tests](../tests/test_projects.py) cover CSV/XLSX/PO round-trips, graph builds, cross-batch TM, term approvals, source updates, and incremental graph rebuilds.
- [smoke_project_graph.py](../smoke_project_graph.py) verified 3 Flare items against live DeepSeek (`1` call, `3` entities, `4` relations, `0` initial approved memory; `runs/p6-deepseek-smoke/acceptance.json`).
