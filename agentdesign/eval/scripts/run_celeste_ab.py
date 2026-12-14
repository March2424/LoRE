#!/usr/bin/env python3
"""Headless A/B benchmark on the stratified 100-item Celeste evaluation set.

Arm A (baseline): Original Graph + Memory + DPO Selector + single-pass translation
                  (game-localization-agent style, no agentdesign hard_check / Pi Reviewer / repair / needs_human).
Arm B (agent):    Full agentdesign autonomous workflow (LangGraph + DPO Selector + hard_check +
                  Pi Reviewer with read-only tools + bounded repair + safe needs_human stopping).
"""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sqlite3
import sys
from time import monotonic
from typing import Any

HERE = Path(__file__).resolve().parent
EVAL_DIR = HERE.parent
AGENTDESIGN = EVAL_DIR.parent
REPO = AGENTDESIGN.parent
RESEARCH = REPO / "game-localization-agent"

for path in (str(AGENTDESIGN), str(RESEARCH / "src")):
    if path not in sys.path:
        sys.path.insert(0, path)

# Ensure Node 22+ is discoverable on remote hosts where node is installed under lore-services.
LORE_NODE_BIN = Path("/root/autodl-tmp/lore-services/node-v22.19.0-linux-x64/bin")
if not shutil.which("node") and LORE_NODE_BIN.is_dir():
    os.environ["PATH"] = f"{LORE_NODE_BIN}:{os.environ.get('PATH', '')}"

from localization_agent.memory import MemoryService, MemoryStore
from localization_agent.models.structured import parse_json_reply
from localization_agent.retrieval.graph import GraphStore
from localization_agent.retrieval.service import GraphConfig, GraphRetriever
from localization_agent.schemas.graph import GraphNode, GraphRef, GraphSnapshot
from localization_agent.schemas.memory import Evidence, Occurrence, TranslationCheck, text_hash

from workbench.evidence import ScopedReviewerRetriever
from workbench.models import ModelFailure, Responses, SELECTION_SCHEMA
from workbench.workflow import TranslationAgent, budget_units, context_echo, hard_problems, localized_output

DEFAULT_MANIFEST = EVAL_DIR / "data" / "celeste_100_manifest.json"
DEFAULT_GRAPH_DB = EVAL_DIR / "data" / "celeste_graph.sqlite"
FALLBACK_WORKBENCH_DB = AGENTDESIGN / "runs" / "projects-service" / "workbench.sqlite"
DEFAULT_OUTPUT = AGENTDESIGN / "runs" / "celeste-eval-100"
PI_PATH = AGENTDESIGN / "pi" / "reviewer.mjs"
DEFAULT_API_URL = "https://tokendance.space/gateway/v1"
DEFAULT_API_MODEL = "deepseek-v4.1-flash-1017"

ENGLISH_WORD_RE = re.compile(r"[A-Za-z]{3,}")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except OSError:
        return False


def resolve_preset(args: argparse.Namespace) -> str:
    if args.offline:
        return "offline"
    if args.preset != "auto":
        return args.preset
    if port_open("127.0.0.1", 8000):
        return "local"
    if os.environ.get(args.api_key_env):
        return "api"
    return "local"


def build_model_config(args: argparse.Namespace) -> dict[str, Any]:
    preset = resolve_preset(args)
    if preset == "api":
        if not os.environ.get(args.api_key_env):
            raise RuntimeError(
                f"--preset api requires environment variable {args.api_key_env} to be set"
            )
        api_role = {
            "base_url": args.api_base_url,
            "model": args.api_model,
            "mode": "api",
            "api_format": "responses",
            "api_key_env": args.api_key_env,
            "thinking": "disabled",
        }
        return {
            **api_role,
            "timeout_seconds": args.timeout_seconds,
            "max_revisions": args.max_revisions,
            "max_calls": args.max_calls_per_item,
            "max_output_tokens": {
                "selector": 1024,
                "translator": args.max_output_tokens,
                "reviewer_source": args.max_output_tokens,
                "reviewer": args.max_output_tokens,
                "repairer": args.max_output_tokens,
                "probe": 512,
            },
            "retrieval": {
                "max_candidates": 16,
                "max_selected": 8,
                "max_soft_tokens": args.max_soft_tokens,
                "max_characters": args.max_characters,
            },
            "roles": {
                "selector": dict(api_role),
                "translator": dict(api_role),
                "reviewer": dict(api_role),
                "repairer": dict(api_role),
            },
        }

    return {
        "base_url": args.translator_url,
        "model": args.translator_model,
        "mode": "local",
        "api_format": "chat_completions",
        "api_key_env": None,
        "thinking": "disabled",
        "timeout_seconds": args.timeout_seconds,
        "max_revisions": args.max_revisions,
        "max_calls": args.max_calls_per_item,
        "max_output_tokens": {
            "selector": 1024,
            "translator": args.max_output_tokens,
            "reviewer_source": args.max_output_tokens,
            "reviewer": args.max_output_tokens,
            "repairer": args.max_output_tokens,
            "probe": 512,
        },
        "retrieval": {
            "max_candidates": 16,
            "max_selected": 8,
            "max_soft_tokens": args.max_soft_tokens,
            "max_characters": args.max_characters,
        },
        "roles": {
            "selector": {
                "base_url": args.selector_url,
                "model": args.selector_model,
                "mode": "local",
                "api_format": "chat_completions",
                "api_key_env": None,
                "thinking": "disabled",
            },
            "translator": {
                "base_url": args.translator_url,
                "model": args.translator_model,
                "mode": "local",
                "api_format": "chat_completions",
                "api_key_env": None,
                "thinking": "disabled",
            },
            "reviewer": {
                "base_url": args.reviewer_url,
                "model": args.reviewer_model,
                "mode": "local",
                "api_format": "chat_completions",
                "api_key_env": None,
                "thinking": "disabled",
            },
            "repairer": {
                "base_url": args.translator_url,
                "model": args.translator_model,
                "mode": "local",
                "api_format": "chat_completions",
                "api_key_env": None,
                "thinking": "disabled",
            },
        },
    }


def resolve_project_context(db_path: Path, project_id: str | None, snapshot_id: str | None) -> tuple[str, str, dict[str, str], dict[str, dict]]:
    """Locate Celeste project, snapshot, key->occurrence_id map, and provenance."""
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "p6_projects" in tables:
            rows = conn.execute("SELECT id, data FROM p6_projects").fetchall()
            chosen = None
            for row in rows:
                data = json.loads(row["data"])
                if project_id and data.get("project_id") == project_id:
                    chosen = data
                    break
                if not project_id and str(data.get("name", "")).lower() == "celeste":
                    chosen = data
                    break
            if chosen is None and rows:
                chosen = json.loads(rows[0]["data"])
            if chosen:
                pid = chosen["project_id"]
                snap = snapshot_id or chosen.get("graph_snapshot")
                key_to_occ: dict[str, str] = {}
                provenance: dict[str, dict] = {}
                if "p6_resources" in tables:
                    for res_row in conn.execute("SELECT occurrence, data FROM p6_resources").fetchall():
                        res = json.loads(res_row["data"])
                        occ_id = res["occurrence_id"]
                        if res.get("key"):
                            key_to_occ[res["key"]] = occ_id
                        provenance[occ_id] = {
                            "occurrence_id": occ_id,
                            "key": res.get("key"),
                            "file": res.get("file"),
                            "location": res.get("location"),
                        }
                if not snap:
                    snaps = conn.execute("SELECT id FROM graph_snapshots WHERE project=?", (pid,)).fetchall()
                    if snaps:
                        snap = snaps[-1][0]
                if pid and snap:
                    return pid, snap, key_to_occ, provenance
    raise RuntimeError(f"Could not resolve Celeste project/graph_snapshot in {db_path}")


def seed_offline_db(db_path: Path, manifest: dict[str, Any]) -> tuple[str, str, dict[str, str], dict[str, dict]]:
    """Build a minimal local MemoryStore + GraphSnapshot when running --offline without workbench.sqlite."""
    pid = "celeste-offline"
    snap_id = "celeste-offline:graph"
    key_to_occ: dict[str, str] = {}
    provenance: dict[str, dict] = {}
    refs: list[GraphRef] = []
    with closing(MemoryStore(db_path)) as store:
        graph = GraphStore(store)
        for idx, item in enumerate(manifest["items"]):
            occ_id = f"resource:{item['id']}"
            occ = Occurrence(
                project_id=pid,
                document_id=f"{pid}:celeste-en-zh.csv",
                occurrence_id=occ_id,
                position=idx,
                source=item["source_text"],
                source_version=1,
                metadata={"native_context": item.get("context", ""), "text_type": item.get("text_type", "")},
                source_lang="en",
                target_lang="zh",
            )
            store.put_source(occ)
            node = GraphNode(
                occ_id, "occurrence", store.game_scope(occ), {"occurrence_id": occ_id},
                (Evidence(occ_id, 1, occ.source),), version=1,
            )
            store.db.execute(
                "INSERT OR IGNORE INTO graph_items VALUES (?,?,?,?,?)",
                ("node", occ_id, 1, pid, json.dumps(asdict(node), ensure_ascii=False)),
            )
            refs.append(GraphRef("node", occ_id, 1))
            key_to_occ[item["id"]] = occ_id
            provenance[occ_id] = {"occurrence_id": occ_id, "key": item["id"], "file": "celeste-en-zh.csv"}
        snap = GraphSnapshot(snap_id, pid, tuple(refs))
        store.db.execute("INSERT OR REPLACE INTO graph_snapshots VALUES (?,?)", (snap_id, json.dumps(asdict(snap), ensure_ascii=False)))
        store.db.commit()
    return pid, snap_id, key_to_occ, provenance


def load_all_occurrences(store: MemoryStore, project_id: str) -> dict[str, Occurrence]:
    rows = store.db.execute(
        "SELECT id, MAX(version) AS v FROM sources WHERE project=? GROUP BY id",
        (project_id,),
    ).fetchall()
    result: dict[str, Occurrence] = {}
    for row in rows:
        occ = store.source(project_id, Evidence(row["id"], row["v"], ""))
        result[occ.occurrence_id] = occ
    return result


def match_occurrence(item: dict[str, Any], key_to_occ: dict[str, str], occ_by_id: dict[str, Occurrence]) -> Occurrence:
    occ_id = key_to_occ.get(item["id"])
    if occ_id and occ_id in occ_by_id:
        return occ_by_id[occ_id]
    for occ in occ_by_id.values():
        if occ.source == item["source_text"]:
            return occ
    raise KeyError(f"Manifest item {item['id']} not found in SQLite sources")


def looks_untranslated(source: str, target: str) -> bool:
    s = source.strip()
    t = target.strip()
    if not t:
        return True
    if s == t and ENGLISH_WORD_RE.search(s) and not CJK_RE.search(t):
        return True
    return False


def sum_usage(trace_events: list[dict[str, Any]]) -> tuple[int, int, int]:
    prompt_toks = 0
    completion_toks = 0
    total_toks = 0
    for ev in trace_events:
        if ev.get("event") != "model_call":
            continue
        usage = ev.get("usage")
        if isinstance(usage, dict):
            prompt_toks += int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            completion_toks += int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
            total_toks += int(usage.get("total_tokens") or 0)
        receipt = ev.get("receipt")
        if isinstance(receipt, dict):
            for call in receipt.get("calls", []):
                u = call.get("usage") or {}
                if isinstance(u, dict):
                    prompt_toks += int(u.get("input") or u.get("prompt_tokens") or u.get("input_tokens") or 0)
                    completion_toks += int(u.get("output") or u.get("completion_tokens") or u.get("output_tokens") or 0)
                    total_toks += int(u.get("totalTokens") or u.get("total_tokens") or 0)
    if total_toks == 0:
        total_toks = prompt_toks + completion_toks
    return prompt_toks, completion_toks, total_toks


def run_baseline_item(
    item: dict[str, Any],
    occ: Occurrence,
    retriever: GraphRetriever,
    models: Responses,
    selector_prompt_tpl: str,
    translator_prompt_tpl: str,
    baseline_prompt_style: str,
    run_id: str,
    snapshot_id: str,
    trace,
    offline: bool,
) -> dict[str, Any]:
    """Arm A: Original Graph + Memory + DPO Selector + single-pass translation (no agentdesign)."""
    started = monotonic()
    pool = retriever.retrieve(occ, retriever.memory.store.view(run_id), snapshot_id)
    trace("retrieval", item=occ.occurrence_id, candidate_pool=asdict(pool))

    observation = retriever.selector_observation(pool)
    choices = dict(zip(
        (entry["id"] for entry in observation["candidates"]),
        (c.id for c in pool.candidates if not c.mandatory),
    ))
    decision = None
    sel_call_id = None
    sel_fallback = None
    if "{observation}" in selector_prompt_tpl:
        sel_prompt = selector_prompt_tpl.format(observation=json.dumps(observation, ensure_ascii=False))
    else:
        sel_prompt = selector_prompt_tpl + "\nResource payload:\n" + json.dumps(observation, ensure_ascii=False)

    try:
        raw_sel, sel_call_id = models.ask(
            "selector", sel_prompt, item=occ.occurrence_id,
            fixture='{"selected_ids":[],"rationale":"offline baseline"}' if offline else None,
            schema=SELECTION_SCHEMA,
        )
        decision = parse_json_reply(raw_sel)
        if (
            not isinstance(decision, dict)
            or set(decision) != {"selected_ids", "rationale"}
            or not isinstance(decision["rationale"], str)
            or not isinstance(decision["selected_ids"], list)
            or any(not isinstance(i, str) or i not in choices for i in decision["selected_ids"])
        ):
            raise ValueError("selector_schema_or_unknown_id")
        pack = retriever.build_context(pool, tuple(choices[i] for i in decision["selected_ids"]))
    except (ModelFailure, ValueError) as err:
        if isinstance(err, ModelFailure):
            sel_call_id = err.call_id
        pack = retriever.build_context(pool)
        sel_fallback = err.code if isinstance(err, ModelFailure) else str(err)

    trace(
        "selection", item=occ.occurrence_id, call_id=sel_call_id, decision=decision,
        fallback=sel_fallback, applied_ids=[c.id for c in pack.selected if not c.mandatory],
        actual_context_pack=asdict(pack),
    )

    if baseline_prompt_style == "small":
        trans_prompt = translator_prompt_tpl.format(
            resource_context=pack.manifest["current_source_context"],
            selected_context=pack.model_context,
            repair="",
            source=occ.source,
        )
    else:
        trans_prompt = translator_prompt_tpl.format(
            source_lang=occ.source_lang,
            target_lang=occ.target_lang,
            source=occ.source,
            source_context=pack.manifest["current_source_context"],
            contexts=pack.model_context,
        )
    status = "committed"
    reason = None
    target = ""
    raw_target = ""
    try:
        raw_target, trans_call = models.ask(
            "translator", trans_prompt, item=occ.occurrence_id,
            fixture=f"[离线基线译文] {occ.source}" if offline else None,
        )
        target = localized_output(occ.source, raw_target)
        trace("draft", item=occ.occurrence_id, call_id=trans_call, target=target, generated=raw_target.strip())
        # Commit unreviewed into Arm A's isolated memory so sequential TM matches original game.py trial behavior.
        check = TranslationCheck(
            occ.occurrence_id, occ.source_version, text_hash(target), pack.context_hash,
            "not-reviewed:baseline", False,
        )
        retriever.commit(occ, target, check, pack, expected_version=0, allow_unreviewed=True)
    except Exception as err:
        status = "failed"
        reason = getattr(err, "code", None) or f"{type(err).__name__}: {err}"

    problems = hard_problems(retriever, occ, target, pack, check_context_echo=True) if target else ["Empty translation"]
    echo_flag = context_echo(target) if target else False
    untrans_flag = looks_untranslated(occ.source, target)

    return {
        "id": item["id"],
        "occurrence_id": occ.occurrence_id,
        "text_type": item["text_type"],
        "context": item["context"],
        "source_text": occ.source,
        "arm": "baseline",
        "status": status,
        "reason": reason,
        "target": target,
        "selector_fallback": sel_fallback,
        "selected_count": len([c for c in pack.selected if not c.mandatory]),
        "candidate_count": len(pool.candidates),
        "hard_problems": problems,
        "context_echo": echo_flag,
        "untranslated": untrans_flag,
        "programmatic_pass": (status == "committed" and not problems and not echo_flag and not untrans_flag),
        "elapsed_ms": round(1000 * (monotonic() - started)),
    }


def run_agent_item(
    item: dict[str, Any],
    occ: Occurrence,
    retriever: ScopedReviewerRetriever,
    models: Responses,
    prompts: dict[str, str],
    run_id: str,
    snapshot_id: str,
    trace,
    offline: bool,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Arm B: Full agentdesign workflow (LangGraph + Pi Reviewer tools + bounded repair + needs_human)."""
    started = monotonic()
    item_events: list[dict[str, Any]] = []

    def item_trace(event: str, **data: Any) -> None:
        ev = {"event": event, **data}
        item_events.append(ev)
        trace(event, **data)

    # Temporarily re-bind models.trace and retriever/agent trace for per-item event capture.
    models.trace = item_trace
    agent = TranslationAgent(retriever, models, prompts, item_trace)

    fixture = {}
    if offline:
        fixture = {
            "selector": '{"selected_ids":[],"rationale":"offline agent"}',
            "translator": f"[离线Agent译文] {occ.source}",
            "reviewer": [{"verdict": "pass", "reason": "offline agent pass"}],
            "repairer": f"[离线Agent修复译文] {occ.source}",
        }

    result = agent.run(
        occ,
        run_id,
        snapshot_id,
        {"case": item["text_type"]},
        fixture,
        lookup_limits={"max_results": 2, "max_result_bytes": 1024},
    )

    target = result.get("target") or ""
    hard_events = [ev for ev in item_events if ev.get("event") == "hard_check"]
    initial_problems = hard_events[0]["problems"] if hard_events else []
    final_problems = hard_events[-1]["problems"] if hard_events else (["Empty translation"] if not target else [])
    review_events = [ev for ev in item_events if ev.get("event") == "review"]
    tool_events = [ev for ev in item_events if ev.get("event") in {"review_tool", "review_lookup"}]
    repack_events = [ev for ev in item_events if ev.get("event") == "review_repack"]
    sel_events = [ev for ev in item_events if ev.get("event") == "selection"]
    repair_events = [ev for ev in item_events if ev.get("event") == "repair"]

    echo_flag = context_echo(target) if target else False
    untrans_flag = looks_untranslated(occ.source, target)
    pass_at_1 = (result.get("first_review") == "pass" and not initial_problems and result.get("status") == "committed")
    final_pass = (result.get("status") == "committed" and not final_problems and not echo_flag and not untrans_flag)

    record = {
        "id": item["id"],
        "occurrence_id": occ.occurrence_id,
        "text_type": item["text_type"],
        "context": item["context"],
        "source_text": occ.source,
        "arm": "agent",
        "status": result.get("status"),
        "reason": result.get("reason"),
        "target": target,
        "first_review": result.get("first_review"),
        "review_attempts": result.get("review_attempts", 0),
        "repaired": bool(repair_events) and result.get("status") == "committed",
        "repair_triggered": bool(repair_events),
        "lookup_status": result.get("lookup_status"),
        "tool_used": (tool_events[0].get("name") or tool_events[0].get("tool")) if tool_events else None,
        "repacked": bool(repack_events),
        "selector_fallback": sel_events[0].get("fallback") if sel_events else None,
        "hard_problems_initial": initial_problems,
        "hard_problems_final": final_problems,
        "context_echo": echo_flag,
        "untranslated": untrans_flag,
        "agent_pass_at_1": pass_at_1,
        "agent_final_pass": final_pass,
        "programmatic_pass": (bool(target) and not final_problems and not echo_flag and not untrans_flag),
        "review_reasons": [ev.get("reason") for ev in review_events if ev.get("reason")],
        "elapsed_ms": round(1000 * (monotonic() - started)),
    }
    return record, item_events


def summarize_arm(arm: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(records)
    if n == 0:
        return {"arm": arm, "n": 0}
    total_calls = sum(r.get("model_calls", 0) for r in records)
    total_ms = sum(r.get("elapsed_ms", 0) for r in records)
    total_prompt_toks = sum(r.get("prompt_tokens", 0) for r in records)
    total_comp_toks = sum(r.get("completion_tokens", 0) for r in records)
    summary: dict[str, Any] = {
        "arm": arm,
        "n": n,
        "status_counts": dict(Counter(r["status"] for r in records)),
        "programmatic_pass_count": sum(1 for r in records if r.get("programmatic_pass")),
        "programmatic_pass_rate": round(sum(1 for r in records if r.get("programmatic_pass")) / n, 4),
        "context_echo_count": sum(1 for r in records if r.get("context_echo")),
        "untranslated_count": sum(1 for r in records if r.get("untranslated")),
        "selector_fallback_count": sum(1 for r in records if r.get("selector_fallback")),
        "total_model_calls": total_calls,
        "avg_model_calls": round(total_calls / n, 2),
        "total_elapsed_ms": total_ms,
        "avg_elapsed_ms": round(total_ms / n, 1),
        "prompt_tokens": total_prompt_toks,
        "completion_tokens": total_comp_toks,
    }
    if arm == "baseline":
        summary["hard_problem_count"] = sum(1 for r in records if r.get("hard_problems"))
    else:
        repair_trig = sum(1 for r in records if r.get("repair_triggered"))
        repair_ok = sum(1 for r in records if r.get("repaired"))
        summary.update({
            "agent_pass_at_1_count": sum(1 for r in records if r.get("agent_pass_at_1")),
            "agent_pass_at_1_rate": round(sum(1 for r in records if r.get("agent_pass_at_1")) / n, 4),
            "agent_final_pass_count": sum(1 for r in records if r.get("agent_final_pass")),
            "agent_final_pass_rate": round(sum(1 for r in records if r.get("agent_final_pass")) / n, 4),
            "needs_human_count": sum(1 for r in records if r.get("status") == "needs_human"),
            "needs_human_rate": round(sum(1 for r in records if r.get("status") == "needs_human") / n, 4),
            "repair_triggered_count": repair_trig,
            "repair_success_count": repair_ok,
            "repair_success_rate": round(repair_ok / repair_trig, 4) if repair_trig else None,
            "tool_used_count": sum(1 for r in records if r.get("tool_used")),
            "tool_used_counts": dict(Counter(r["tool_used"] for r in records if r.get("tool_used"))),
            "lookup_status_counts": dict(Counter(r["lookup_status"] for r in records if r.get("lookup_status"))),
            "repacked_count": sum(1 for r in records if r.get("repacked")),
            "hard_problem_initial_count": sum(1 for r in records if r.get("hard_problems_initial")),
            "hard_problem_final_count": sum(1 for r in records if r.get("hard_problems_final")),
        })
    return summary


def run_arm(
    arm: str,
    manifest: dict[str, Any],
    items: list[dict[str, Any]],
    args: argparse.Namespace,
    output_dir: Path,
    progress_file: Path,
) -> dict[str, Any]:
    arm_dir = output_dir / ("arm_a_baseline" if arm == "baseline" else "arm_b_agent")
    arm_dir.mkdir(parents=True, exist_ok=True)
    records_path = arm_dir / "records.jsonl"
    trace_path = arm_dir / "trace.jsonl"
    run_db = arm_dir / "run.sqlite"

    existing_records = load_jsonl(records_path) if args.resume else []
    done_ids = {r["id"] for r in existing_records}
    records = list(existing_records)

    if not args.resume or not run_db.is_file():
        if args.offline and not args.db.is_file():
            project_id, snapshot_id, key_to_occ, provenance = seed_offline_db(run_db, manifest)
        else:
            if not args.db.is_file():
                raise FileNotFoundError(f"Source SQLite database not found: {args.db}")
            shutil.copy2(args.db, run_db)
            project_id, snapshot_id, key_to_occ, provenance = resolve_project_context(run_db, args.project_id, args.snapshot)
    else:
        if args.offline and not args.db.is_file():
            project_id, snapshot_id, key_to_occ, provenance = (
                "celeste-offline", "celeste-offline:graph",
                {it["id"]: f"resource:{it['id']}" for it in manifest["items"]},
                {f"resource:{it['id']}": {"occurrence_id": f"resource:{it['id']}", "key": it["id"]} for it in manifest["items"]},
            )
        else:
            project_id, snapshot_id, key_to_occ, provenance = resolve_project_context(run_db, args.project_id, args.snapshot)

    model_cfg = build_model_config(args)
    graph_cfg = GraphConfig(**model_cfg["retrieval"])
    prompts = {p.stem: p.read_text(encoding="utf-8") for p in (AGENTDESIGN / "prompts").glob("*.txt")}
    orig_selector_tpl = (RESEARCH / "prompts/selection/context_selector.txt").read_text(encoding="utf-8")
    orig_tpl_name = "translate_game_small.txt" if args.baseline_prompt == "small" else "translate_game.txt"
    orig_translator_tpl = (RESEARCH / "prompts/memory" / orig_tpl_name).read_text(encoding="utf-8")

    run_id = f"celeste-{arm}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{secrets.token_hex(2)}"
    started_wall = monotonic()

    with closing(MemoryStore(run_db)) as store:
        graph = GraphStore(store)
        memory = MemoryService(store)
        if not store.db.execute("SELECT 1 FROM runs WHERE id=?", (run_id,)).fetchone():
            knowledge = f"{run_id}:knowledge"
            store.create_snapshot(knowledge, project_id)
            store.start_run(run_id, project_id, None, "en", "zh", knowledge, mode="game_resources")

        occ_by_id = load_all_occurrences(store, project_id)
        all_ids = frozenset(occ_by_id.keys())
        if arm == "baseline":
            retriever = GraphRetriever(graph, memory, graph_cfg, token_counter=budget_units, allowed_source_ids=all_ids)
        else:
            retriever = ScopedReviewerRetriever(
                graph, memory, graph_cfg, token_counter=budget_units,
                initial_ids=all_ids, review_ids=all_ids, provenance=provenance,
            )

        for idx, item in enumerate(items, 1):
            if item["id"] in done_ids:
                continue
            occ = match_occurrence(item, key_to_occ, occ_by_id)
            item_events: list[dict[str, Any]] = []

            def item_trace(event: str, **data: Any) -> None:
                ev = {"event": event, **data}
                item_events.append(ev)
                append_jsonl(trace_path, {"arm": arm, "item_id": item["id"], **ev})

            models = Responses(model_cfg, item_trace, PI_PATH, offline=args.offline)
            if arm == "baseline":
                rec = run_baseline_item(
                    item, occ, retriever, models, orig_selector_tpl, orig_translator_tpl,
                    args.baseline_prompt, run_id, snapshot_id, item_trace, args.offline,
                )
            else:
                rec, captured = run_agent_item(
                    item, occ, retriever, models, prompts, run_id, snapshot_id,
                    lambda event, **data: append_jsonl(trace_path, {"arm": arm, "item_id": item["id"], "event": event, **data}),
                    args.offline,
                )
                item_events = captured

            p_tok, c_tok, t_tok = sum_usage(item_events)
            rec["model_calls"] = models.calls
            rec["prompt_tokens"] = p_tok
            rec["completion_tokens"] = c_tok
            rec["total_tokens"] = t_tok
            append_jsonl(records_path, rec)
            records.append(rec)

            elapsed_total = monotonic() - started_wall
            newly_done = len(records) - len(existing_records)
            eta_s = round((elapsed_total / max(1, newly_done)) * (len(items) - len(records)))
            live_summary = summarize_arm(arm, records)
            write_json_atomic(progress_file, {
                "updated_at": now_iso(),
                "current_arm": arm,
                "completed": len(records),
                "total": len(items),
                "last_item_id": item["id"],
                "last_status": rec["status"],
                "eta_seconds": eta_s,
                "metrics": live_summary,
            })

    summary = summarize_arm(arm, records)
    write_json_atomic(arm_dir / "summary.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--db", type=Path, default=None,
                        help="Source SQLite DB (defaults to eval/data/celeste_graph.sqlite or runs/projects-service/workbench.sqlite)")
    parser.add_argument("--project-id", type=str, default=None)
    parser.add_argument("--snapshot", type=str, default=None)
    parser.add_argument("--arm", choices=["baseline", "agent", "both"], default="both")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N manifest items")
    parser.add_argument("--resume", action="store_true", help="Resume from existing records.jsonl")
    parser.add_argument("--offline", action="store_true", help="Dry-run using deterministic offline fixtures")
    parser.add_argument("--preset", choices=["auto", "api", "local"], default="auto",
                        help="Model backend preset: auto (detect local :8000 else API), api (external gateway), or local")
    parser.add_argument("--api-base-url", default=DEFAULT_API_URL)
    parser.add_argument("--api-model", default=DEFAULT_API_MODEL)
    parser.add_argument("--api-key-env", default="DEEPSEEK_API_KEY")
    parser.add_argument("--translator-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--translator-model", default="qwen3-14b")
    parser.add_argument("--selector-url", default="http://127.0.0.1:8001/v1")
    parser.add_argument("--selector-model", default="selector-dpo")
    parser.add_argument("--reviewer-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--reviewer-model", default="qwen3-14b")
    parser.add_argument("--baseline-prompt", choices=["original", "small"], default="small",
                        help="Baseline translator template: small (translate_game_small.txt) or original (translate_game.txt)")
    parser.add_argument("--max-revisions", type=int, default=1)
    parser.add_argument("--max-calls-per-item", type=int, default=12)
    parser.add_argument("--max-soft-tokens", type=int, default=2048)
    parser.add_argument("--max-characters", type=int, default=12000)
    parser.add_argument("--max-output-tokens", type=int, default=4096)
    parser.add_argument("--timeout-seconds", type=int, default=240)
    args = parser.parse_args()

    if args.db is None:
        args.db = DEFAULT_GRAPH_DB if DEFAULT_GRAPH_DB.is_file() else FALLBACK_WORKBENCH_DB

    if not (AGENTDESIGN / "pi/node_modules/@earendil-works/pi-agent-core").exists():
        raise RuntimeError("Missing pi/node_modules; run npm --prefix pi ci in agentdesign/")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    items = manifest["items"][: args.limit] if args.limit else manifest["items"]
    args.output.mkdir(parents=True, exist_ok=True)
    progress_file = args.output / "progress.json"

    active_preset = resolve_preset(args)
    arms = ["baseline", "agent"] if args.arm == "both" else [args.arm]
    results = {}
    for arm in arms:
        print(f"[{now_iso()}] Starting arm={arm} preset={active_preset} ({len(items)} items) -> {args.output}", flush=True)
        results[arm] = run_arm(arm, manifest, items, args, args.output, progress_file)
        print(f"[{now_iso()}] Finished arm={arm}: {json.dumps(results[arm], ensure_ascii=False)}", flush=True)

    comparison = {
        "generated_at": now_iso(),
        "manifest": str(args.manifest),
        "sample_size": len(items),
        "offline": args.offline,
        "preset": active_preset,
        "settings": {
            "baseline_prompt": args.baseline_prompt,
            "max_soft_tokens": args.max_soft_tokens,
            "max_characters": args.max_characters,
            "max_output_tokens": args.max_output_tokens,
            "max_revisions": args.max_revisions,
        },
        "models": (
            {"api": {"url": args.api_base_url, "model": args.api_model, "key_env": args.api_key_env}}
            if active_preset == "api"
            else {
                "translator": {"url": args.translator_url, "model": args.translator_model},
                "selector": {"url": args.selector_url, "model": args.selector_model},
                "reviewer": {"url": args.reviewer_url, "model": args.reviewer_model},
            }
        ),
        "arms": results,
    }
    write_json_atomic(args.output / "ab_summary.json", comparison)
    print(f"Wrote {args.output / 'ab_summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
