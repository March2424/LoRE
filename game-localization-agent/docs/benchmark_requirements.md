# Entity-Relation Extraction Input: Four-Column Standalone Records

```csv
id,source_text,text_type,context
```

Uses the simplified localization contract (`localization-text/0.2`) with standalone CSV rows.

Each row is independent, with no `group_id`, outer grouping, or substitute fields. Inputs are fed in batches; row order and batch co-occurrence must not be used as evidence for entity ownership, speaker identity, or scene continuity. Edges may be omitted when `source_text` and `context` do not establish a relation.

`context` retains only native clues with English labels; file paths, keys, versions, and occurrence locations remain in backend metadata. See [EXTRACTION_SCHEMA.md](EXTRACTION_SCHEMA.md) for the full extraction specification.

| Field | Content | Purpose |
| :--- | --- | --- |
| `id` | Unique ID per text occurrence | Required; referenced by entity mentions and relation evidence |
| `source_text` | Original source text | Primary basis for entity/relation extraction; required, without background summaries, reference translations, or model rewrites |
| `text_type` | Dialogue, item name, item description, skill name, skill description, UI, etc. | Mapped from native fields when possible; `unknown` otherwise |
| `context` | Concise native metadata from source assets | Preserves speaker tags, trigger conditions, explicit references, etc.; left empty if absent |

`context` carries compact key-value clues using English labels:

| Type | `context` Example | Purpose |
| --- | --- | --- |
| NPC dialogue | `npc_name=Abasi, Traveling Merchant; utterance_role=npc` | Identifies speaker |
| Player dialogue | `npc_name=Abasi, Traveling Merchant; utterance_role=player` | Prevents attributing player lines in NPC files to the NPC |
| Conditional line | `requires_status=emp_journal_finish` | Prevents turning conditional facts into unconditional ones |
| Item / book reference | `book=books/merchants_journal.txt` | Preserves native cross-resource clues |
| UI label | `panel=audio; option=SFX` | Clarifies purpose of short UI strings |

## Flare Snapshot Export

[flare_entity_input_v0.2.csv](../data/flare/flare_entity_input_v0.2.csv) contains 4,416 occurrences from the pinned snapshot, reusing `record_id` from `source.jsonl` as `id` without merging duplicate strings. CSV export reads only source texts and [entity_input_background.jsonl](../data/flare/entity_input_background.jsonl), never Chinese references. Source files, line numbers, and revisions are stored in backend evidence rather than model input columns.

Regenerate the CSV from published background evidence at the repository root (standard library only):

```bash
python3 scripts/export_flare_entity_input.py
```

If a local pinned `raw` snapshot is available, rebuild background evidence and export (Python 3.10+):

```bash
PYTHONPATH=src python3 scripts/export_flare_entity_input.py --raw-root artifacts/flare_full_v0.2/raw
```

This reuses the adapter's `INCLUDE`/`APPEND`, module fallback, and occurrence resolution, halting if rebuilt source records diverge from the published snapshot. Although the full organizer writes reference-side data into temporary offline artifacts, the CSV and background native clues are built strictly from source fields and temporary artifacts never enter model inputs.

| Native Clue | CSV Representation and Boundary |
| --- | --- |
| Speaker info | Resource header `name` -> `npc_name`; `you` -> `utterance_role=player`, `him`/`her` -> `utterance_role=npc`. Never guesses speakers from filenames. |
| Trigger conditions | Preserves all raw `requires_*` values, order, and repeated keys in the current resource block without rewriting into natural language. |
| Explicit references | Preserves native `book` and `npc` references without treating them directly as approved entity relations. |
| Execution events | Preserves raw `set_status`, `unset_status`, and `pickup_status` fields as declarations within the block/item without implying execution or trigger conditions. |
| UI context | Extracts `panel` and `option` from enclosing `cfg_tabs[...].setOption...` calls (e.g., `panel=audio; option=SFX`), or leaves empty if no explicit call exists. |

Adjacent lines, name/description pairings, inferred locations, module groupings, and background summaries are never copied into `context`. Empty `context` does not imply unconditional facts or lack of relations. Key-value strings are formatted for model readability and escaped via a standard CSV writer.

Verification: 1,819 raw files matched the pinned download manifest hashes, and all 4,416 source records reproduced identically. Compared with the initial CSV, 551 records gained native clues (22 book references and 44 UI panel/option pairs). Native evidence maps each item to file, line number, and pinned revision while keeping IDs, source text, and `text_type` unchanged. 14 offline tests passed, and `import_benchmark` imported all 4,416 records across 368 batches.

Coverage spans translatable occurrences and native clues supported by the pinned snapshot adapter without claiming full C++ expression or control-flow parsing. Upstream licenses and attribution follow [Flare Data README](../data/flare/v0.2/README.md#experimental-boundary--licensing).
