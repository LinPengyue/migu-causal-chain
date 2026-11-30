#!/usr/bin/env python3
"""用 11.23 eval_offline/online_strip 口径评 FanEdit（先 build datasets_fanedit）。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "algo"))
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--include-known-dev", action="store_true")
    ap.add_argument(
        "--benchmark-dir",
        type=Path,
        default=Path(
            "/data2/lpy1/worktrees/migu-sportscausal-template-gen/benchmark/fanedit/v1.1.1-d-review"
        ),
    )
    ap.add_argument("--data-dir", type=Path, default=ROOT / "datasets_fanedit")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "reports" / "fanedit_1123_method")
    args = ap.parse_args()

    if not args.skip_build:
        from build_fanedit_datasets import main as build_main

        argv = [
            "--benchmark-dir",
            str(args.benchmark_dir),
            "--out-dir",
            str(args.data_dir),
        ]
        if args.include_known_dev:
            argv.append("--include-known-dev")
        build_main_argv = argv
        # build_fanedit_datasets.main uses argparse from sys.argv — call via subprocess-like
        import build_fanedit_datasets as bfd

        old = sys.argv
        try:
            sys.argv = ["build_fanedit_datasets.py"] + build_main_argv
            bfd.main()
        finally:
            sys.argv = old

    import eval_common

    eval_common.DATA = args.data_dir.resolve()
    eval_common.REPORTS = args.out_dir.resolve()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # offline strip gold_events
    import eval_offline_strip

    off = eval_offline_strip.main(
        [
            "--event-source",
            "gold_events",
            "--out",
            str(args.out_dir / "eval_offline_strip.json"),
        ]
    )
    # online strip gold_events stream
    import eval_online_strip

    on = eval_online_strip.main(
        [
            "--stream-source",
            "gold_events",
            "--out",
            str(args.out_dir / "eval_online_strip.json"),
        ]
    )

    summary = {
        "protocol": "11.23casual_chain eval_offline/online_strip on FanEdit-built datasets",
        "data_dir": str(args.data_dir),
        "benchmark_dir": str(args.benchmark_dir),
        "offline_strip": {
            "total_gold": off.get("total_gold"),
            "strict_matched": off.get("strict_matched"),
            "logic_complete_rate": off.get("logic_complete_rate"),
            "precision": off.get("precision"),
            "n_matches": off.get("n_matches"),
            "n_pred_total": off.get("n_pred_total"),
        },
        "online_strip": {
            "total_gold": on.get("total_gold"),
            "strict_matched": on.get("strict_matched"),
            "logic_complete_rate": on.get("logic_complete_rate"),
            "precision": on.get("precision"),
            "n_matches": on.get("n_matches"),
            "over_45s_rate": on.get("over_45s_rate"),
            "latency_p50_ms": (on.get("latency") or {}).get("p50_ms")
            if isinstance(on.get("latency"), dict)
            else on.get("latency_p50"),
            "latency_p90_ms": (on.get("latency") or {}).get("p90_ms")
            if isinstance(on.get("latency"), dict)
            else on.get("latency_p90"),
        },
        "baseline_交付_out": {
            "offline_logic": 82.15,
            "offline_precision": 93.01,
            "online_logic": 71.62,
            "online_precision": 72.79,
        },
    }
    (args.out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
