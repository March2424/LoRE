# Datasets

| Dataset | Rows | Entry File | Notes |
| --- | --- | --- | --- |
| Flare v0.2 | 4,416 | [flare/flare_entity_input_v0.2.csv](flare/flare_entity_input_v0.2.csv) | Action RPG dialogue, UI, and item descriptions |
| Shattered Pixel Dungeon v4.0.2 | 5,607 | [shattered/v4.0.2/shattered_entity_input.csv](shattered/v4.0.2/shattered_entity_input.csv) | Roguelike UI, items, and character lines |
| Naev `123fdc1` | 36,572 | [naev/snapshot-123fdc1/naev_entity_input.csv](naev/snapshot-123fdc1/naev_entity_input.csv) | Space RPG dialogue, missions, ships, and system messages |
| News Commentary v18.1 & GuoFeng V1 TEST_2 | — | [TEST_DATA.md](TEST_DATA.md) | Upstream directory layout and download instructions |
| Custom Demo | 2 | [demo/benchmark.csv](demo/benchmark.csv) | Minimal end-to-end sample for smoke runs |

Details for each game dataset are in [flare/v0.2/README.md](flare/v0.2/README.md), [shattered/v4.0.2/README.md](shattered/v4.0.2/README.md), and [naev/snapshot-123fdc1/README.md](naev/snapshot-123fdc1/README.md). General-domain training and evaluation data follow [sample/README.md](../sample/README.md), LoongDocMT, [GuoFeng-Webnovel](https://github.com/longyuewangdcu/GuoFeng-Webnovel), and DocMTAgent; schema definitions are in [../docs/EXTRACTION_SCHEMA.md](../docs/EXTRACTION_SCHEMA.md).

`graphs/source-graphs.tar.gz` archives the prebuilt SQLite source graphs, and `inference.formal prepare` extracts them on demand. `graphs/tokenizer.json` is the Qwen3-8B tokenizer used for length estimation during retrieval.

Re-importing from upstream raw snapshots requires cloning the source repositories and running:

```bash
python3 scripts/download_flare_sources.py
python3 scripts/build_flare_full.py
python3 scripts/build_shattered.py
python3 scripts/build_naev.py
```

For custom 4-column localization CSV files (see [demo/localization.csv](demo/localization.csv)), split them into source text and aligned references via `scripts/import_localization_csv.py`.
