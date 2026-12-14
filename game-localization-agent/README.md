# Game Localization Agent

This repository implements a game localization agent based on a source entity-relation graph and run-level memory. For each batch of source texts ordered by occurrence location, it retrieves evidence from the source entity-relation graph and active memory. A trained Qwen3-8B selector (Teacher SFT + offline DPO) chooses optional soft evidence while preserving mandatory hard rules before passing the prompt to the translator. Verified translations and extracted soft memories are written back to memory for reuse within the same run; evaluation reads aligned references separately to prevent leakage.

```text
├── data/          # Benchmark datasets, source graphs, and upstream raw data notes
├── src/           # Graph building, retrieval, prompt formatting, hard validation, memory, and metrics
├── configs/       # Smoke, inference, retrieval, and COMET configuration files
├── prompts/       # Translator, extractor, and teacher trajectory prompts
├── sample/        # Teacher SFT trajectory generation and DPO preference pair collection
├── train/         # Qwen3-8B SFT / DPO training scripts and LoRA/DeepSpeed recipes
├── inference/     # Smoke tests, end-to-end translation, and formal experimental evaluation
├── evaluate/      # Score summaries and metric recomputation scripts
├── scripts/       # Data conversion, collection, training preparation, and statistical scripts
├── tests/         # Unit and regression tests
└── installation/  # Extra requirements for tests, Doc-COMET, and LTCR
```

Public non-game datasets follow [LoongDocMT](https://github.com/YutongWang1216/LoongDocMT). The graph-structured memory design draws on the DelTA memory component pinned at a specific commit; third-party licenses and attributions are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 1. End-to-End Pipeline from CSV

Python 3.11 or newer is recommended. First set `PYTHONPATH`:

```bash
export PYTHONPATH=.:src:scripts
```

Offline smoke test (build graph from demo CSV -> extract entities -> retrieve -> build prompt -> translate with mock backend -> verify memory writeback):

```bash
python3 -m inference.smoke --output outputs/smoke-offline
```

To test live DeepSeek API calls end to end, set `DEEPSEEK_API_KEY` and run:

```bash
python3 -m inference.smoke --backend deepseek --output outputs/smoke-deepseek
```

## 2. Using Your Own Data

Prepare a UTF-8 CSV file with 4 columns `id,source_text,text_type,context` (see [data/README.md](data/README.md) for details). Run entity extraction and graph construction first:

```bash
python3 scripts/run_benchmark_agent.py data/demo/benchmark.csv --project demo --config configs/submission.smoke.json --db outputs/demo/graph.sqlite --output outputs/demo/extraction.json
```

Install the retrieval dependencies (`configs/requirements-retrieval.txt`) and run inference translation:

```bash
python3 -m pip install -r configs/requirements-retrieval.txt
python3 -m inference.translate --project demo --graph outputs/demo/graph.sqlite --config configs/submission.inference.json --tokenizer data/graphs/tokenizer.json --output outputs/demo/translation
```

Add `--ids` to translate only specific item IDs; items whose `id` is tagged `unreviewed` can still enter the graph as background context. To preview prompt construction without calling the translator API, add `--dry-run`.

## 3. Formal Experiments and Tests

Full experimental commands and descriptions are in [docs/EXPERIMENT.md](docs/EXPERIMENT.md); data collection is in [sample/README.md](sample/README.md); training recipes are in [train/recipes/](train/recipes/); metric recomputation is in [evaluate/README.md](evaluate/README.md). To run the test suite:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r installation/requirements-test.txt
python -m unittest discover -s tests
```

Formal source re-extraction requires GNU gettext (`msgfmt`/`xgettext`) and the optional upstream raw snapshots described in [data/README.md](data/README.md).

## 4. Evaluation Summary

Summary statistics in [evaluate/summary.json](evaluate/summary.json) cover 24 general-domain conditions, 9 Naev-100 multi-model conditions, and 5 Naev-300 ablation conditions (4,788 translation records in total). Out of 100 discovered unit tests, 91 passed and 9 were skipped due to missing optional raw upstream snapshots or historical sampling artifacts; 14 Naev BLEU-4 scores were recomputed and exact-matched.
