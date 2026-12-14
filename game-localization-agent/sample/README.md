# Data Collection (SFT and DPO)

Set `PYTHONPATH` and export your DeepSeek/OpenAI-compatible teacher API key before running data collection:

```bash
export PYTHONPATH=.:src:scripts
export LLM_API_KEY="your-api-key"
```

## Teacher Trajectories and SFT Data

Run `sample.bootstrap`, prepare training sources with `prepare_training_data.py`, and generate teacher trajectories with `generate_teacher_trajectories.py` (`prepare` -> `run` -> `export`; default `--max-cost 2`). This yields 1,966 game-domain trajectories and 1,199 public general-domain trajectories (3,165 in total).

For public non-game sources (`NEWS_DATA` pointing to LoongDocMT `data/news_commentary_v18.1` and `GUOFENG_DATA` pointing to DocMTAgent `data/guofeng_v1/TEST_2`; see [../data/README.md](../data/README.md)):

```bash
python3 scripts/prepare_multidomain_sources.py --news-dir "$NEWS_DATA" --guofeng-dir "$GUOFENG_DATA"
python3 scripts/run_multidomain_collection.py --prepare-only
python3 scripts/align_multidomain_graphs.py
python3 scripts/prepare_multidomain_teacher.py
python3 scripts/run_multidomain_teacher.py
```

Note: News held-out evaluation documents are excluded from training splits, while GuoFeng `TEST_2` serves as seen adaptation data. Remove `--prepare-only` when executing live collection.

## DPO Preference Data

Set `QWEN_8B` to the Qwen3-8B base model path and `SELECTOR_SFT_ADAPTER` to the trained SFT LoRA adapter:

```bash
python3 scripts/prepare_training_data.py
python3 -m sample.bootstrap
python3 scripts/plan_dpo_sources.py
python3 scripts/run_dpo_collection.py prepare --stage s1
python3 scripts/run_dpo_collection.py run --stage s1
python3 scripts/finalize_dpo_collection.py
```

Candidate rollouts are scored with sentence-level COMET (`sCOMET`), and preference pairs are constructed only from strictly positive score margins. Specify `--stage` (`s1`, `s2`, `s3`) to process each curriculum stage.
