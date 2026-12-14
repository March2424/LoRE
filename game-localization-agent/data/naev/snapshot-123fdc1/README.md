# Naev Snapshot (`123fdc1`)

Source localization dataset extracted from Naev main repository commit `123fdc1be96d350fdff04cd2f61e2c66c99badd5` and assets repository commit `7dcc63f767d6657b737686722f868575fbf8e5c8`, totaling 36,572 source rows (`translated=26,131`, `missing=5,486`, `fuzzy=4,955`).

## Files

- [naev_entity_input.csv](naev_entity_input.csv) (36,572 rows): 4-column input CSV for entity extraction and translation.
- [references.jsonl](references.jsonl): Aligned Simplified Chinese reference records.
- [background/provenance.jsonl](background/provenance.jsonl): File and symbol provenance for each source record.
- [background/generation.json](background/generation.json): Extraction run configuration and summary counts.
- [background/source_catalog.jsonl](background/source_catalog.jsonl) (23,186 entries): Extracted `.pot`/catalog source strings.
- [background/unresolved_calls.jsonl](background/unresolved_calls.jsonl): Dynamic localization calls that could not be statically resolved.
- [background/parse_warnings.jsonl](background/parse_warnings.jsonl): Non-fatal parser warnings encountered during extraction.
- [orphan_references.jsonl](orphan_references.jsonl): Catalog translations without matching static source call sites.

## Notes & Licensing

- Includes `plural_form` entries for gettext plural rules.
- Three whitespace-only rows with `text_type=formatting` are filtered/rejected by `MemoryStore` validation.
- Detailed documentation: [../../../docs/NAEV_DATA.md](../../../docs/NAEV_DATA.md).
- Attribution & licenses: [ATTRIBUTION.txt](ATTRIBUTION.txt), [LICENSE.txt](LICENSE.txt), [GPL-3.0.txt](GPL-3.0.txt), [CC-BY-SA-4.0.txt](CC-BY-SA-4.0.txt).
