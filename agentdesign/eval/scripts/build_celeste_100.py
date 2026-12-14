#!/usr/bin/env python3
"""Build a deterministic, stratified 100-item Celeste evaluation manifest."""

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import random
import re

HERE = Path(__file__).resolve().parent
EVAL_DIR = HERE.parent
AGENTDESIGN = EVAL_DIR.parent
DEFAULT_CSV = AGENTDESIGN / "celeste-offline-demo" / "celeste-en-zh.csv"
DEFAULT_OUT = EVAL_DIR / "data" / "celeste_100_manifest.json"

QUOTAS = {
    "dialogue": 35,
    "ui": 27,
    "tutorial": 10,
    "checkpoint_name": 8,
    "narrative": 5,
    "collectible_text": 4,
    "character_name": 4,
    "chapter_title": 3,
    "location_name": 3,
    "credits": 1,
}

PLACEHOLDER_RE = re.compile(r"\{[^{}\n]+\}|%[sd]|\[[^\]\n]+\]")


def has_placeholders(text: str) -> bool:
    return bool(PLACEHOLDER_RE.search(text))


def bucket_key(row: dict) -> tuple[bool, bool, int]:
    src = row["source_text"]
    length_bin = 0 if len(src) < 30 else 1 if len(src) < 120 else 2
    return (has_placeholders(src), "\n" in src, length_bin)


def stratified_pick(items: list[dict], k: int, rng: random.Random) -> list[dict]:
    if len(items) <= k:
        return list(items)
    buckets: dict[tuple, list[dict]] = defaultdict(list)
    for item in items:
        buckets[bucket_key(item)].append(item)
    for key in buckets:
        rng.shuffle(buckets[key])

    picked: list[dict] = []
    ordered_keys = sorted(buckets.keys(), reverse=True)
    while len(picked) < k:
        progressed = False
        for key in ordered_keys:
            if buckets[key] and len(picked) < k:
                picked.append(buckets[key].pop())
                progressed = True
        if not progressed:
            break
    return picked


def main() -> None:
    rng = random.Random(20261124)
    with DEFAULT_CSV.open(encoding="utf-8", newline="") as handle:
        rows = []
        for idx, row in enumerate(csv.DictReader(handle), start=2):
            rows.append({
                "id": row["id"],
                "csv_row": idx,
                "source_text": row["source_text"],
                "text_type": row["text_type"],
                "context": row["context"],
                "has_placeholders": has_placeholders(row["source_text"]),
                "has_newline": "\n" in row["source_text"],
                "char_len": len(row["source_text"]),
            })

    by_type: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_type[row["text_type"]].append(row)

    selected: list[dict] = []
    for text_type, quota in QUOTAS.items():
        pool = by_type[text_type]
        if text_type == "dialogue":
            # Ensure iconic prologue/chapter-1 scenes with recurring speakers are included.
            anchor_ids = {"CH0_GRANNY", "CH1_THEO_A", "CH1_THEO_B"}
            anchors = [r for r in pool if r["id"] in anchor_ids]
            rest = [r for r in pool if r["id"] not in anchor_ids]
            picked = anchors + stratified_pick(rest, quota - len(anchors), rng)
        else:
            picked = stratified_pick(pool, quota, rng)
        selected.extend(picked)

    selected.sort(key=lambda r: r["csv_row"])
    assert len(selected) == 100, f"Expected 100 items, got {len(selected)}"

    manifest = {
        "dataset": "celeste-en-zh",
        "source_csv": str(DEFAULT_CSV.relative_to(AGENTDESIGN)),
        "seed": 20261124,
        "total_source_rows": len(rows),
        "sample_size": len(selected),
        "text_type_counts": dict(Counter(r["text_type"] for r in selected)),
        "with_placeholders": sum(1 for r in selected if r["has_placeholders"]),
        "with_newline": sum(1 for r in selected if r["has_newline"]),
        "items": selected,
    }
    DEFAULT_OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {DEFAULT_OUT} ({len(selected)} items): {manifest['text_type_counts']}")


if __name__ == "__main__":
    main()
