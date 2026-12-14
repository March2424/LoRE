#!/usr/bin/env python3
"""Print live progress of the Celeste A/B evaluation and LLM Judge run."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
EVAL_DIR = HERE.parent
DEFAULT_RUN_DIR = EVAL_DIR.parent / "runs" / "celeste-eval-100"


def read_json(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def gpu_status() -> str:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total", "--format=csv,noheader"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3,
        ).strip()
        return out
    except Exception:
        return "n/a"


def render_once(run_dir: Path) -> None:
    ab_prog = read_json(run_dir / "progress.json")
    arm_a_sum = read_json(run_dir / "arm_a_baseline" / "summary.json")
    arm_b_sum = read_json(run_dir / "arm_b_agent" / "summary.json")
    judge_prog = read_json(run_dir / "judge" / "judge_progress.json")
    judge_sum = read_json(run_dir / "judge" / "judge_summary.json")

    print(f"=== Celeste Eval Monitor ({run_dir}) ===")
    print(f"GPU: {gpu_status()}")
    if ab_prog:
        m = ab_prog.get("metrics", {})
        print(
            f"Active Arm: {ab_prog.get('current_arm')} | "
            f"{ab_prog.get('completed')}/{ab_prog.get('total')} | "
            f"last={ab_prog.get('last_item_id')} ({ab_prog.get('last_status')}) | "
            f"ETA={ab_prog.get('eta_seconds')}s"
        )
        print(f"  Live metrics: {json.dumps(m, ensure_ascii=False)}")
    if arm_a_sum:
        print(
            f"[Arm A Baseline] n={arm_a_sum.get('n')} | prog_pass={arm_a_sum.get('programmatic_pass_rate')} | "
            f"calls={arm_a_sum.get('total_model_calls')} | avg_ms={arm_a_sum.get('avg_elapsed_ms')}"
        )
    if arm_b_sum:
        print(
            f"[Arm B Agent]    n={arm_b_sum.get('n')} | pass@1={arm_b_sum.get('agent_pass_at_1_rate')} | "
            f"final_pass={arm_b_sum.get('agent_final_pass_rate')} | needs_human={arm_b_sum.get('needs_human_count')} | "
            f"repaired={arm_b_sum.get('repair_success_count')}/{arm_b_sum.get('repair_triggered_count')} | "
            f"tool_used={arm_b_sum.get('tool_used_count')} | avg_ms={arm_b_sum.get('avg_elapsed_ms')}"
        )
    if judge_prog:
        print(
            f"[LLM Judge]      {judge_prog.get('completed')}/{judge_prog.get('total')} | "
            f"elapsed={judge_prog.get('elapsed_seconds')}s | last={judge_prog.get('last_id')}"
        )
    if judge_sum:
        print(
            f"[Judge Summary]  baseline_ext_pass={judge_sum['baseline']['external_pass_at_1_rate']} "
            f"(score={judge_sum['baseline']['mean_score_1_to_5']}) | "
            f"agent_ext_pass={judge_sum['agent']['external_pass_at_1_rate']} "
            f"(score={judge_sum['agent']['mean_score_1_to_5']}) | "
            f"pref={judge_sum['pairwise_preference']}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--watch", type=int, default=0, help="Refresh interval in seconds (0 = print once)")
    args = parser.parse_args()

    if args.watch <= 0:
        render_once(args.run_dir)
        return 0
    while True:
        print("\033c", end="")
        render_once(args.run_dir)
        time.sleep(args.watch)


if __name__ == "__main__":
    raise SystemExit(main())
