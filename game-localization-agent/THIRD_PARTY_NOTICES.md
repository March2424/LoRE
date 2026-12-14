# Third-Party Sources and Licenses

## DocMTAgent / DelTA

- Repository: [YutongWang1216/DocMTAgent](https://github.com/YutongWang1216/DocMTAgent).
- Verified date: 2026-10-28.
- Pinned commit: `6dde70acc9e60fd2533c2ca467eb327884d20dab`.
- Paper: [DelTA: An Online Document-Level Translation Agent Based on Multi-Level Memory, ICLR 2025](https://openreview.net/forum?id=hoYFLRNbhc).
- Upstream license: Apache License 2.0; full text in [the bundled license](third_party/DocMTAgent/LICENSE). No separate NOTICE file was found at that commit.

### DelTA Baseline Runtime

`third_party/DocMTAgent/` includes `infer/infer_qwen.py`, prompts for both translation directions, and retrieval prompts from the pinned commit. [delta_runtime.py](scripts/delta_runtime.py) directly loads the four upstream memory classes and injects local Qwen calls with scoped candidate ID resolution. Formal inference and offline tests read the bundled files directly. If running historical `run_delta_eval.py prepare` to verify the upstream Git commit, point `upstream` in the config to a full Git checkout of that commit.

## Qwen2.5-7B-Instruct budget tokenizer

`data/graphs/tokenizer.json` is from [Qwen/Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) at revision `a09a35458c702b33eeacc393d103063234e8bc28`. This is a tokenizer asset used for context budgeting. See the [Apache 2.0 license text](third_party/DocMTAgent/LICENSE) and the [original tokenizer provenance](data/graphs/tokenizer-provenance.json).
