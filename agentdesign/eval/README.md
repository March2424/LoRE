# LoRE Agent Evaluation Suite (`agentdesign/eval`)

This directory contains the end-to-end **Celeste-100 (EN→ZH)** autonomous agent evaluation scripts, stratified benchmark manifest, sanitized source-graph SQLite database, sample inputs, LLM-as-a-Judge evaluator, and archived evaluation results/traces.

## Directory Structure

```text
eval/
├── README.md
├── scripts/
│   ├── build_celeste_100.py        # Deterministic stratified 100-item sampler from celeste-en-zh.csv
│   ├── run_celeste_ab.py           # Headless A/B evaluator (--offline / --preset api / --preset local)
│   ├── judge_celeste.py            # Blinded external LLM Judge (Responses API) & human-check scoring
│   └── monitor_celeste.py          # Real-time progress & GPU monitor
├── data/
│   ├── celeste_100_manifest.json   # Frozen 100-item stratified manifest (all 10 text_type categories)
│   ├── celeste_graph.sqlite        # Sanitized Celeste source DB & entity graph (533 sources, 1,152 graph items, 0 secrets)
│   └── sample_inputs/              # Representative inputs for ordinary, changed, and failure scenarios
│       ├── ordinary_task.json
│       ├── changed_request.json
│       └── failure_case.json
└── results/
    ├── celeste_100_baseline_original/  # Original translate_game.txt baseline (exposes context leakage)
    ├── celeste_100_baseline_strong/    # Strong baseline (translate_game_small.txt, 2,048 budget)
    ├── celeste_100_agent/              # Full Agent closed loop (LangGraph + Pi Reviewer + bounded repair)
    └── celeste_100_judge/              # Strong Baseline vs. Agent blinded LLM Judge & 20-item human check
```

## Quick Start (run from `agentdesign/`)

### 1. Offline Smoke Verification (no GPU or API key required; uses labeled mock receipts)

```bash
cd agentdesign
.venv/bin/python eval/scripts/run_celeste_ab.py --offline --limit 5 --output runs/eval-smoke
.venv/bin/python eval/scripts/judge_celeste.py --offline --run-dir runs/eval-smoke --human-sample-size 4
.venv/bin/python eval/scripts/monitor_celeste.py --run-dir runs/eval-smoke
```

### 2. API-Only Mode Without Local GPU Servers (Recommended)

Configure an OpenAI Responses-compatible credential via `DEEPSEEK_API_KEY` to run both the translation/agent loop and LLM Judge without local GPUs:

```bash
cd agentdesign
export DEEPSEEK_API_KEY="your_api_key_here"

# Run Strong Baseline vs. Full Agent (defaults to eval/data/celeste_graph.sqlite)
.venv/bin/python eval/scripts/run_celeste_ab.py \
  --preset api \
  --api-base-url https://tokendance.space/gateway/v1 \
  --api-model deepseek-v4.1-flash-1017 \
  --output runs/celeste-eval-api

# Run blinded external LLM-as-a-Judge evaluation
.venv/bin/python eval/scripts/judge_celeste.py \
  --run-dir runs/celeste-eval-api \
  --base-url https://tokendance.space/gateway/v1 \
  --model deepseek-v4.1-flash-1017 \
  --workers 4
```

### 3. Local GPU Model Mode (Reproducing the RTX 4090 Experiments)

With local `qwen3-14b` on `:8000` and `selector-dpo` on `:8001`:

```bash
cd agentdesign
.venv/bin/python eval/scripts/run_celeste_ab.py \
  --preset local \
  --baseline-prompt small \
  --max-soft-tokens 2048 \
  --max-characters 12000 \
  --max-output-tokens 2048 \
  --output runs/celeste-eval-100-local
```

### 4. Monitoring & Human-Check Agreement Scoring

```bash
# Watch live progress
.venv/bin/python eval/scripts/monitor_celeste.py --run-dir runs/celeste-eval-api --watch 5

# Compute human-LLM agreement and Cohen's kappa after filling human_pass (1/0)
.venv/bin/python eval/scripts/judge_celeste.py \
  --score-human-check eval/results/celeste_100_judge/human_check_sample.csv
```

## Summary of Archived Celeste-100 Results

- **Original Baseline (`translate_game.txt`, `B_soft=1024`)**: Programmatic pass rate `4.0% (4/100)`, exposing severe JSON/context leakage when retrieved context follows `Source`.
- **Strong Baseline (`translate_game_small.txt`, `B_soft=2048`)**: Programmatic pass rate `84.0% (84/100)`, External Judge Pass@1 `81.0%`, committing all `16` broken/untranslated items directly to memory.
- **Full Agent (`agentdesign/`, `B_soft=1024`)**: Programmatic pass rate **`91.0% (91/100)`** (`0` `context_echo`), External Judge Pass@1 **`82.0%`**, `dialogue (n=35)` External Pass@1 **`68.57%` vs. `60.00%`**, internal `Pass@1 = 79.0%` → `Final Pass = 82.0%` after bounded repair (`5/12 = 41.67%`), and safe escalation of `16.0%` risky/unverified items to `needs_human`.
- **Blinded Human Check (`n=20`)**: Human–LLM agreement **`75.0%`** ($\kappa = 0.4792$); under blinded human evaluation, Full Agent achieved **`81.8% (9/11)`** vs. Strong Baseline **`55.6% (5/9)`**.
