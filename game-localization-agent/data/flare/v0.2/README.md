# Flare Full Localization Text (`localization-text/0.2`)

This dataset packages the complete English source text and aligned Chinese reference translations extracted from Flare (`flare-game` commit `af6eee6d...` and `flare-engine` commit `4075191d...`), totaling 4,416 source entries (3,800 bilingual pairs and 616 untranslated entries).

## Files

| File | Rows | Description |
| --- | --- | --- |
| `flare_bilingual.csv` | 3,800 | UTF-8 with BOM CSV (4 columns: `text_type,source_text,reference_text,context`, LF line endings) |
| `flare_untranslated.csv` | 616 | UTF-8 with BOM CSV of entries without Chinese references |
| `source.jsonl` | 4,416 | Full source records in `localization-text/0.2` schema |
| `references.jsonl` | 3,800 | Aligned Simplified Chinese references keyed by record ID |
| `coverage.json` | — | Per-scope coverage statistics |
| `manifest.json` | — | Snapshot metadata, upstream commits, and row counts |

To read JSONL records in Python:

```python
import json
from pathlib import Path

records = [json.loads(line) for line in Path("source.jsonl").read_text(encoding="utf-8").splitlines() if line]
```

To import the CSV tables through the repository importer:

```bash
python3 scripts/import_localization_csv.py data/flare/v0.2/flare_bilingual.csv --output-dir outputs/flare_import
```

## Coverage Breakdown

| Scope | Bilingual | Untranslated |
| --- | --- | --- |
| Empyrean | 2,818 | 1 |
| Engine UI & messages | 665 | 6 |
| `fantasycore` | 94 | 1 |
| Engine defaults | 20 | 0 |
| Alpha Demo | 201 | 539 |
| Dev tutorial & other | 2 | 69 |
| **Total** | **3,800** | **616** |

Summary statistics: 2,464 keys (2,148 non-empty), 626/638 item names translated, 64/75 item descriptions translated, 2,044 distinct English strings / 2,114 distinct bilingual pairs, 538 empty catalog translations, and 78 missing from the `.po` catalog.

## Provenance and Auxiliary Files

- [background/provenance.jsonl](background/provenance.jsonl): Source file paths, line ranges, and gettext context metadata.
- [background/dialogue_order.jsonl](background/dialogue_order.jsonl): Ordered dialogue sequences across 93 dialogue blocks.
- [background/view_row_lookup.jsonl](background/view_row_lookup.jsonl): Lookup index mapping view rows back to source IDs.

## Experimental Boundary & Licensing

- All records carry `split=unassigned`.
- Note for evaluation filtering: 86 bilingual entries have Chinese text identical to the English source, and 95 entries contain no CJK characters.
- Upstream commits: `flare-game` (`af6eee6d...`) and `flare-engine` (`4075191d...`).
- Attribution & licenses: [ATTRIBUTION.txt](ATTRIBUTION.txt), [licenses/CC-BY-SA-3.0.txt](licenses/CC-BY-SA-3.0.txt), [licenses/GPL-3.0.txt](licenses/GPL-3.0.txt).
- Detailed build documentation: [../../../docs/DATA.md](../../../docs/DATA.md).
