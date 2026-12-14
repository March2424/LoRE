# Shattered Pixel Dungeon v4.0.2 (`localization-text/0.2`)

Source localization dataset extracted from upstream commit `57a4e06a4caf162446d1c28caa7983f0493fecf0` in `localization-text/0.2` format.

## Files

- [shattered_entity_input.csv](shattered_entity_input.csv) (5,607 rows): 4-column input CSV for entity extraction and translation.
- [references.jsonl](references.jsonl) (5,606 records): Aligned Chinese reference translations.
- [background/provenance.jsonl](background/provenance.jsonl): Java source file, class/method context, and resource key provenance.
- [background/unresolved_calls.jsonl](background/unresolved_calls.jsonl) (366 records): Dynamic `Messages.get(...)` calls that could not be statically resolved.
- [background/empty_source_keys.jsonl](background/empty_source_keys.jsonl) (3 records): Resource keys with empty English source strings.
- [manifest.json](manifest.json): Snapshot metadata and counts.

## Extraction Details & Licensing

- Extracted across 9 English `.properties` language bundles containing 4,973 non-empty English keys.
- Uses Java AST analysis (`if/else`, `switch`, `yell`, `tell`, `GLog`) to reconstruct surrounding dialogue and UI context.
- All records carry `split=unassigned`.
- Detailed documentation: [../../../docs/SHATTERED_DATA.md](../../../docs/SHATTERED_DATA.md).
- Attribution & license: [ATTRIBUTION.txt](ATTRIBUTION.txt), [LICENSE.txt](LICENSE.txt).
