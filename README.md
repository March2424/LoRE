# LoRE: A Memory-Guided Game Localization Agent with Preference-Trained Context Selection

- **Group**: Group 50
- **Members**: Xiao Shuyu (`3036806591`), Luo Kai (`3036838726`), Yan Wenda (`3036793744`), Zhu Lianjie (`3036838269`)
- **Submitted Version**: `LoRE v1.0 (base commit 47997fc815d5307c9c2fcfcd241128190909787a + agentdesign bug fixes & eval suite)`

LoRE supports bidirectional English–Simplified Chinese localization across game dialogue, quest descriptions, item names, and UI strings. The system integrates a quote-anchored source entity-relation graph, a five-view versioned memory store, an SFT+DPO evidence selector, and an autonomous review-and-repair workflow (LangGraph + Pi Agent Core read-only tool lookup + bounded self-repair + safe `needs_human` escalation) into a runnable Web workbench, interactive CLI, and batch evaluation suite.

**End-to-End Workflow**: Import CSV / XLSX / PO → Build Source Graph → Retrieve & DPO Context Selection → Draft Translation → Programmatic Hard Check → Pi Reviewer Active Evidence Lookup → Bounded Repair or Human Escalation (`needs_human`) → Approved Memory Commit & Native-Format Export.

---

## 1. Dependencies, Environment, and Hardware / Service Requirements

- **Operating System**: macOS / Linux / Windows
- **Runtime**:
  - Python **`>= 3.14`** (verified on `3.14.7` / `3.14.10`; `uv` recommended)
  - Node.js **`>= 22.19.0`** (verified on `22.19.0` / `24.14.0`, required by `pi/` Reviewer runtime and `web/` frontend build)
- **Dependency Locks**:
  - Full application & evaluation dependencies: [agentdesign/requirements-api.txt](agentdesign/requirements-api.txt) (`fastapi`, `uvicorn`, `langgraph`, `openai`, `openpyxl`, `polib`, `pytest`, etc.)
  - Lightweight CLI dependencies: [agentdesign/requirements.txt](agentdesign/requirements.txt)
  - Pi Agent lockfile: [agentdesign/pi/package-lock.json](agentdesign/pi/package-lock.json) (`@earendil-works/pi-agent-core`, `@earendil-works/pi-ai`)
  - Web frontend lockfile: [agentdesign/web/package-lock.json](agentdesign/web/package-lock.json)
- **Model Service & Hardware Options (no local GPU required when using external API or offline mode)**:
  1. **External API Mode (runs fully without local GPUs)**: Requires a paid OpenAI Responses-compatible API credential `DEEPSEEK_API_KEY` (default endpoint: `https://tokendance.space/gateway/v1`, default model: `deepseek-v4.1-flash-1017`).
  2. **Local GPU Mode (used in Celeste-100 experiments)**: Single 48 GB GPU (verified on NVIDIA RTX 4090) serving `qwen3-14b` on `:8000` (translator/reviewer/repairer/extractor) and `selector-dpo` on `:8001` (SFT+DPO context selector).
  3. **Offline Mock Mode (`--offline`)**: Zero GPU, zero network, zero API cost; uses deterministic mock fixtures to verify the full workflow, API, and evaluation pipeline.

---

## 2. Setup and Running the Application (Independent of Notebooks)

### 2.1 Install Dependencies (from repository root into `agentdesign/`)

```bash
cd agentdesign
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-api.txt
npm --prefix pi ci
npm --prefix web ci
npm --prefix web run build
```

> On Windows PowerShell, replace `.venv/bin/python` with `.\.venv\Scripts\python.exe`.

### 2.2 Start the Web Workbench and Task API (Main Entry Point)

- **Offline Mock Mode (no API key or GPU required)**:
  ```bash
  cd agentdesign
  .venv/bin/python run_api.py --projects-only --offline --port 8766
  ```
- **Live External API Mode (runs fully without local model servers using `DEEPSEEK_API_KEY`)**:
  ```bash
  cd agentdesign
  export DEEPSEEK_API_KEY="your_api_key_here"
  .venv/bin/python run_api.py --projects-only --port 8766
  ```
- Access after startup:
  - Web Workbench: `http://127.0.0.1:8766/` (supports `EN / 中文` UI toggle in the top-right; custom OpenAI-compatible endpoints can also be configured under **Models**)
  - OpenAPI Docs: `http://127.0.0.1:8766/docs`
- **Interactive CLI Entry Point** (in a separate terminal):
  ```bash
  cd agentdesign
  .venv/bin/python run_cli.py --url http://127.0.0.1:8766
  ```

---

## 3. Tests and Evaluation Commands

### 3.1 Unit Tests and Offline Fault-Injection Checks

```bash
cd agentdesign

# Install pytest and run backend, memory-isolation, human-review, glossary maintenance, and deletion tests
uv pip install --python .venv/bin/python pytest
.venv/bin/python -m pytest tests/ -q

# Optional (requires separately supplied frozen Naev graph at outputs/naev_full_2026-11-01/graph.sqlite):
# .venv/bin/python run_p0.py --offline
# .venv/bin/python run_p0.py --p1 --offline
```

### 3.2 End-to-End Agent Evaluation (`agentdesign/eval/`)

See [agentdesign/eval/README.md](agentdesign/eval/README.md) for full details. A sanitized, credential-free Celeste graph database is bundled at `agentdesign/eval/data/celeste_graph.sqlite`.

- **Offline Smoke Verification (Mock Receipts)**:
  ```bash
  cd agentdesign
  .venv/bin/python eval/scripts/run_celeste_ab.py --offline --limit 5 --output runs/eval-smoke
  .venv/bin/python eval/scripts/judge_celeste.py --offline --run-dir runs/eval-smoke --human-sample-size 4
  ```
- **API-Only Mode Without Local Model Servers (requires `export DEEPSEEK_API_KEY=...`)**:
  ```bash
  cd agentdesign
  export DEEPSEEK_API_KEY="your_api_key_here"
  .venv/bin/python eval/scripts/run_celeste_ab.py --preset api --output runs/celeste-eval-api
  .venv/bin/python eval/scripts/judge_celeste.py --run-dir runs/celeste-eval-api --workers 4
  ```
- **Local GPU Model Mode (reproducing Celeste-100 experiments)**:
  ```bash
  cd agentdesign
  .venv/bin/python eval/scripts/run_celeste_ab.py --preset local --baseline-prompt small --max-soft-tokens 2048 --output runs/celeste-eval-100-local
  ```
- **Live Monitoring and Human-Check Agreement Scoring**:
  ```bash
  cd agentdesign
  .venv/bin/python eval/scripts/monitor_celeste.py --run-dir runs/celeste-eval-api --watch 5
  .venv/bin/python eval/scripts/judge_celeste.py --score-human-check eval/results/celeste_100_judge/human_check_sample.csv
  ```

### 3.3 Core Component & Benchmark Reproduction Package (`game-localization-agent/`)

[game-localization-agent/](game-localization-agent/README.md) contains LoRE's underlying research components (source entity graph extraction, five-view versioned memory store, Qwen3-8B SFT+DPO context selector training recipes) as well as benchmark datasets, evaluation scripts, and score summaries for News Commentary, GuoFeng, Naev-100, and Naev-300. See [game-localization-agent/README.md](game-localization-agent/README.md) for full details.

- **Key Subdirectories & Paths**:
  - `game-localization-agent/src/localization_agent/`: Core modules for entity graphs, memory storage, scoped retrieval, selection, and model adapters (imported directly by `agentdesign/`)
  - `game-localization-agent/data/`: Game snapshots (`naev/`, `shattered/`, `flare/`), general benchmarks (`news_commentary/`, `guofeng/`), `test_manifest.json`, and sample inputs (`demo/`)
  - `game-localization-agent/evaluate/`: Score summaries (`summary.json`) and metric recomputation scripts (`reproduce.py`, `verify.py`)
  - `game-localization-agent/scripts/`, `prompts/`, `configs/`, `train/`: Graph extraction, DPO collection, SFT/DPO recipes, and LLM Judge scoring scripts
- **Quick Verification & Tests (run inside `game-localization-agent/`, Python `3.11+`)**:
  ```bash
  cd game-localization-agent
  export PYTHONPATH=.:src:scripts

  # Offline two-item pipeline smoke check
  python3 -m inference.smoke --output outputs/smoke-offline

  # Offline unit tests (optional: pip install -r installation/requirements-test.txt first)
  python3 -m unittest discover -s tests
  ```
  With `DEEPSEEK_API_KEY` set, add `--backend deepseek` to run the live API smoke test: `python3 -m inference.smoke --backend deepseek --output outputs/smoke-deepseek`.

---

## 4. Sample Inputs, Evaluation Results, and Trace Index

- **Three Required Sample Inputs**:
  - Ordinary task: [agentdesign/eval/data/sample_inputs/ordinary_task.json](agentdesign/eval/data/sample_inputs/ordinary_task.json)
  - Changed request: [agentdesign/eval/data/sample_inputs/changed_request.json](agentdesign/eval/data/sample_inputs/changed_request.json)
  - Failure & recovery cases: [agentdesign/eval/data/sample_inputs/failure_case.json](agentdesign/eval/data/sample_inputs/failure_case.json)
- **Archived Celeste-100 Evaluation Results & Categorized Traces**:
  - Original Baseline (context/JSON leakage failure traces): [agentdesign/eval/results/celeste_100_baseline_original/](agentdesign/eval/results/celeste_100_baseline_original/)
  - Strong Baseline (`translate_game_small.txt`, 2048): [agentdesign/eval/results/celeste_100_baseline_strong/](agentdesign/eval/results/celeste_100_baseline_strong/)
  - Full Agent (`ordinary_pass`, `repair_success`, `needs_human_safe_stop`, and `hard_check_failure` traces): [agentdesign/eval/results/celeste_100_agent/](agentdesign/eval/results/celeste_100_agent/)
  - Blinded LLM Judge & 20-Item Human Check Results: [agentdesign/eval/results/celeste_100_judge/](agentdesign/eval/results/celeste_100_judge/)

---

## 5. Access, Credentials, and Mock / Dependency Disclosures

- **No Embedded Credentials**: All API keys, secret tables (`p6_secrets`), and runtime call ledgers have been stripped from this submission package. Live model calls read credentials exclusively from `DEEPSEEK_API_KEY` or transient Web UI profile settings.
- **Mocks and Optional External Dependencies**:
  - `run_api.py --offline`, `run_p0.py --offline`, `run_celeste_ab.py --offline`, `judge_celeste.py --offline`, and `inference.smoke` (without `--backend deepseek`) use deterministic in-code mock fixtures strictly for offline workflow verification without network or API access.
  - `run_p0.py` (when run directly instead of `run_api.py --projects-only`) expects an external frozen Naev SQLite database at `outputs/naev_full_2026-11-01/graph.sqlite` (excluded from the lightweight package; raw Naev source CSVs and provenance are included under [game-localization-agent/data/naev/](game-localization-agent/data/naev/), while `agentdesign/eval/data/celeste_graph.sqlite` bundles a ready-to-run Celeste source graph).

## Directory Overview

| Directory / File | Contents |
| --- | --- |
| [agentdesign/](agentdesign/README.md) | Web workbench, interactive CLI, LangGraph + Pi Agent core, and `eval/` evaluation suite |
| [game-localization-agent/](game-localization-agent/README.md) | Core graph/memory/selector source (`src/`), datasets (`data/`), benchmark evaluation (`evaluate/`), and training/scoring scripts (`scripts/`, `train/`) |
