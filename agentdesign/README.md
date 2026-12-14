# LoRE Localization Agent Workbench (`agentdesign`)

The CLI supports P0 closed-loop translation and P1 active evidence lookup, P2 provides the local task API, P3 delivers the browser workbench with native Gettext PO round-tripping, P4 adds glossary maintenance with preview/apply/rollback, and P5 provides editor feedback collection, policy replay, and release management. Python and LangGraph orchestrate batch state, retrieval, deterministic hard checks, and versioned commits. The translation/selection/repair models communicate via OpenAI-compatible Responses or Chat Completions endpoints, while Pi Agent Core runs the reviewer loop with read-only access to the local source graph, approved memory, and versioned evidence. See [ROADMAP.md](ROADMAP.md) for phase details.

| Location | Contents |
| --- | --- |
| `web/` | React + TypeScript workbench (`web/dist/` holds the prebuilt bundle; `web/design/` holds style sources) |
| `run_api.py` | FastAPI server, SQLite checkpoints, and single background worker |
| `run_p0.py` & `workbench/` | CLI batch runner, Responses adapter, LangGraph translation loop, scoped read-only graph lookup |
| `pi/` | Pi Reviewer runtime, native tool-call bridge, streaming receipts, and `package-lock.json` |
| `eval/` | Celeste-100 end-to-end A/B evaluation scripts, sanitized graph DB, sample inputs, and archived results |
| `configs/` | Gateway budgets, fixed Naev manifests, evidence scopes, and offline mock fixtures |
| `prompts/` | Role-specific prompt templates for intent, selection, translation, review, and repair |
| `runs/` | Local runtime artifacts (excluded from submission packages) |

## Setup and Running

Execute inside `agentdesign/`. Verified on Python `3.14.7`/`3.14.10` and Node `22.19.0`/`24.14.0` (Pi dependencies require Node `>= 22.19.0`).

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-api.txt
npm --prefix pi ci
npm --prefix web ci
npm --prefix web run build
```

## Starting the LoRE Web Workbench

Start with an empty project library (`--projects-only`) and optionally `--offline` for mock fixtures without API credentials:

```bash
# Offline mock mode (no API key required)
.venv/bin/python run_api.py --projects-only --offline --port 8766

# Live API mode (set DEEPSEEK_API_KEY first, or configure model profiles in Web UI)
export DEEPSEEK_API_KEY="your_api_key_here"
.venv/bin/python run_api.py --projects-only --port 8766
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe run_api.py --projects-only --offline --port 8766
```

Open the [Local Workbench](http://127.0.0.1:8766/) (or [API Docs](http://127.0.0.1:8766/docs)), create a project, and import a CSV, XLSX, or UTF-8 PO file. After building the source graph, select resources to launch translation tasks, handle any `needs_human` items in the Review view, and export translated files with exclusion reports. Offline and live modes store data in separate SQLite directories.

To use the interactive CLI in another terminal:

```bash
.venv/bin/python run_cli.py --url http://127.0.0.1:8766
```

## P0 / P1 CLI Verification (Optional Frozen Naev Snapshot)

If you have the optional frozen Naev source graph at `outputs/naev_full_2026-11-01/graph.sqlite` (or pass `--db /path/to/graph.sqlite`; source CSVs and provenance are in [game-localization-agent/data/naev/](../game-localization-agent/data/naev/snapshot-123fdc1/README.md)):

```bash
.venv/bin/python run_p0.py --offline
.venv/bin/python run_p0.py --p1 --offline
# Live gateway checks (requires DEEPSEEK_API_KEY):
.venv/bin/python run_p0.py --probe
.venv/bin/python run_p0.py
.venv/bin/python run_p0.py --p1
```

Exit code `1` indicates a mismatch against the expected manifest; inspect `summary.json` and `trace.jsonl`.

## Evaluation Suite (`eval/`)

For end-to-end Celeste-100 evaluation (supporting `--offline`, external API `--preset api`, and local GPU `--preset local`), see [eval/README.md](eval/README.md).
