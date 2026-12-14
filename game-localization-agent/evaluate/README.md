# Evaluation and Reproducibility

First set `PYTHONPATH` and run metric recomputation as needed:

```bash
export PYTHONPATH=.:src:scripts
python3 -m evaluate.reproduce prepare --output outputs/rescore
```

## BLEU-4

Computed using `sacrebleu==2.6.0` (matches `configs/requirements-retrieval.txt`).

## sCOMET

Install [../configs/requirements-comet.txt](../configs/requirements-comet.txt) (`unbabel-comet==2.2.7`) and download [WMT22 COMET-DA](https://huggingface.co/Unbabel/wmt22-comet-da). Set `COMET_CHECKPOINT` to the checkpoint path (batch size 8; pass `--gpus 0` for CPU or `--gpus 1` for GPU).

## Doc-COMET

Requires a dedicated Python 3.9 environment with `doc-mt-metrics` pinned at commit `5385cc28930aae9924edcb3201645dd3810b12c0`:

```bash
export DOC_MT_METRICS=/path/to/doc-mt-metrics
python3.9 -m pip install pip==23.3.2
python3.9 -m pip install -r installation/requirements-doccomet.txt
```

Set `HF_HOME` if using a local Hugging Face cache, then run `scripts/score_general_comet_dcomet.py` via `evaluate.reproduce`.

## LTCR

Install [../installation/requirements-ltcr.txt](../installation/requirements-ltcr.txt), download `en_core_web_sm==3.8.0`, and clone `awesome-align` pinned at commit `5f150d45bbe51e167daf0a84abebaeb07c3323d1`. Set `LTCR_TOOLS` to the tool directory and ensure `mbert/` is present under it to compute `LTCR-1` and `LTCR-1f`.
