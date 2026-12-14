# Entity-Relation Extraction Specification: `game-graph/1.1`

Date: 2026-10-31. This document defines the minimal general extraction protocol for downstream games; the current three games serve as input samples. Implementation lives in [schemas/extraction.py](../src/localization_agent/schemas/extraction.py), and the machine-readable schema is in [extraction.schema.json](../configs/extraction.schema.json).

## Inputs and Entity Types

Inputs use the four-column format `id,source_text,text_type,context`, with no `group_id`, outer grouping, or Chinese references. Each row retains an independent identity, while file and version metadata remain in the backend. Empty `context` or `unknown` types do not block extraction.

| Type | Scope |
| --- | --- |
| `character` | People, NPCs, enemies, and explicit player characters; role titles used as character references are allowed without merging distinct individuals |
| `skill` | Skills, spells, abilities, and independently referencable effects |
| `item` | Referencable objects, equipment, materials, tools, and vehicles; no game-specific top-level types are added |
| `location` | Locations, regions, planets, and star systems |
| `organization` | Organizations and factions |
| `quest` | Quests and independently referencable questlines |

Only extract referencable entities that aid cross-text comprehension and terminology consistency; avoid creating entities for arbitrary numbers, adjectives, script variables, or placeholders, and do not add menu entity types just for UI coverage.

## Relations and Directionality

| Relation | Source -> Target | Meaning |
| --- | --- | --- |
| `MENTIONS` | text -> entity | Mentions or unambiguously refers to an entity |
| `DEFINES` | text -> entity | Names, describes, or explains an entity; name labels themselves can define an entry |
| `SPOKEN_BY` | text -> `character` | Speaker of the line |
| `ADDRESSED_TO` | text -> `character` | Explicit addressee of the line |
| `MEMBER_OF` | `character` -> `organization` | Currently active organizational membership |
| `LOCATED_IN` | entity -> `location` | Location membership or conditional placement fact |
| `COUNTERS` | `skill`/`item` -> `skill`/`item` | Counters or negates, rather than a generic association |
| `USES` | `character`/`organization`/`item` -> `skill`/`item` | Character, organization, or item uses an ability or object |
| `PART_OF` | entity -> entity | Part-whole relation; does not replace character membership or item ownership |

Version 1 omits a generic `RELATED_TO` edge. Models may propose multiple well-evidenced relations from the list above, but should not invent uninformative edges. Legacy structural relations in the graph store are outside this extraction output vocabulary.

## Output Conventions

Entity fields: `key,name,entity_type,reuse_id,evidence`. `key` is a batch-local identifier; `reuse_id` is an existing candidate entity ID or `null`. Each identity appears once per batch. Reuse is permitted when name and type match with compatible semantics; keep distinct identities when ambiguous.

Relation fields: `key,source,target,relation,conditions,evidence`, optionally with `basis,reason`. Endpoints use `text:<row_id>` or `entity:<local_key>`; all entity endpoints must appear in the batch's entity array, including reused ones.

- `basis` defaults to `direct`; use `inferred` with a brief `reason` when relying on paraphrase, alias, coreference, or local semantic inference. After programmatic checks, both enter retrieval while retaining their distinction in graph attributes.
- `evidence` is one or more `{id,field,quote}` objects where `field` is `source` or `context` and `quote` is a non-empty verbatim substring from that field. Quotes may be short and do not need to spell out the entire relation verbatim. Multiple quotes may be combined, but adjacent rows or batch co-occurrence alone are not evidence.
- `conditions` maps metadata keys to lists of strings (`{}` when unconditional). Conditional facts use `requirements=[full native context]` rather than guessing script-variable plot meanings. Never turn negated, hypothetical, or past relations into unconditional current positive facts.
- Programmatic checks validate IDs, references, types, locatable quotes, and endpoint types; they do not require literal word-for-word restatement of semantics.

For example, `Mara wields Emberblade.` supports `character` Mara, `item` Emberblade, and `Mara USES Emberblade` with `basis=inferred`, `reason="Wielding a weapon implies using it"`, and a quote from that line. Conversely, `Basic melee attack` appearing adjacent to `Slash` does not justify `DEFINES` by row order alone, nor does `case WARRIOR` prove the speaker is Warrior.

## Single-Pass Extraction and Programmatic Admission

To control cost, each batch calls the extraction model once without a separate semantic-review model call. Programmatic checks verify schema fields, types, endpoints, reference existence, quote localization, and known native triggers before writing to the retrievable graph.

`BuildResult` contains `entities`, `edges`, `extraction_call`, and `verification` (`program_only`). New entities and edges retain this tag, with `reviewer` set to `program:graph-contract`. `approved` in the store means admitted by the programmatic contract for retrieval, not human or secondary-model verification.

Reasonable semantic inferences are admitted with `basis=inferred` and `reason`. Raw extraction responses and inputs are stored in `model_calls` without secondary `decisions` or `review_call` payloads.

## Candidate Entities and Relations in Prompts

Allowed entity types, relation types, directionality, and definitions are injected dynamically from the Python schema via `{entity_types}`, `{relation_types}`, `{entity_definitions}`, and `{relation_definitions}` so prompts never drift from the schema.

Two candidate sources are provided:

- **Existing entity catalog**: `Existing catalog: {catalog}` is populated at runtime with approved, valid entity IDs, names, and types in the current project, ranked by batch relevance within item/token budgets. The first batch typically receives `[]`, and the model may still discover new entities.
- **Allowed relation types**: `Allowed relation types` and directionality definitions specify the nine admissible relations for proposing triples, which are then validated programmatically in one pass without re-sending the entire historical graph on every batch.

A rendered prompt example is available at [extraction_prompt_preview.txt](../examples/extraction_prompt_preview.txt) (constructed from synthetic text and sample IDs). Actual model inputs can be inspected in the `prompt` field of `model_calls` in SQLite.

Version 1.1 removed the unaccepted draft `ship` top-level type and adjusted `USES` endpoints. Databases created with legacy relation definitions are not silently rewritten; use a fresh database path rather than automatic migration.
