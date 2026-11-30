#!/usr/bin/env python3
"""Run 11.23 rule-only strip on FanEdit event_inputs, project, and score with evaluate.py.

Diagnostic only (PROVISIONAL FanEdit references). Does not read causal_chains as input.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "algo"))
sys.path.insert(0, str(ROOT / "eval"))

from strip_adapter import AlgoStripAdapter  # noqa: E402

_TYPE_NORM = {
    "shot": "shot",
    "goal": "goal",
    "header_goal": "goal",
    "save": "keeper_save",
    "keeper_save": "keeper_save",
    "pass": "pass",
    "assist": "assist",
    "corner_kick": "corner",
    "corner": "corner",
    "free_kick": "free_kick",
    "penalty": "penalty",
    "penalty_": "penalty",
    "throw_in": "throw_in",
    "dribble_past": "dribble_past",
    "dribble_breakthrough": "dribble_breakthrough",
    "ball_possession": "pass",
    "goal_line_clearance": "goal_line_clearance",
    "win_an_aerial_duel": "aerial_won",
    "defensive_action": "successful_tackle",
    "successful_tackle": "successful_tackle",
    "interception": "interception",
    "video_assistant_referee": "var",
    "var": "var",
    "foul_being_fouled": "foul",
    "foul": "foul",
    "red_card": "red_card",
    "second_yellow_red": "second_yellow_red",
    "yellow_card": "yellow_card",
    "substitution": "substitution",
    "referees_decision": "controversy",
    "referee_decision": "controversy",
    "possession_lost": "possession_lost",
    "cross": "cross",
    "header_shot": "header_shot",
    "players_enter_the_pitch": "player_entrance",
    "kick_off": "match_start",
    "aerial_won": "aerial_won",
    "lineup": "lineup",
    "full_time": "full_time",
    "receive_a_card": "receive_a_card",
    "own_goal": "own_goal",
}

# 11.23 template_id → FanEdit public (category, subtype)
TEMPLATE_TO_FANEDIT = {
    "individual_breakthrough_goal": ("结果链", "其他"),
    "team_buildup_goal": ("结果链", "其他"),
    "corner_coop_goal": ("结果链", "角球传中进球链"),
    "corner_cross_goal": ("结果链", "角球传中进球链"),
    "rebound_follow_up_goal": ("结果链", "射门被扑后补射进球链"),
    "turnover_counter_goal": ("结果链", "抢断/反击/失误后直接进球链"),
    "penalty_scored_chain": ("结果链", "点球命中链"),
    "red_card_decision_chain": ("结果链", "红牌判罚链"),
    "outcome_other": ("结果链", "其他"),
    "goal_disallowed_chain": ("修正链", "进球无效链"),
    "var_penalty_cancelled_chain": ("修正链", "VAR取消点球链"),
    "var_overturn_chain": ("修正链", "VAR改判链"),
    "shot_save_chain": ("险情链", "射门扑救链"),
    "shot_post_bar_chain": ("险情链", "射中门柱/横梁链"),
    "second_phase_after_frame_chain": ("险情链", "门框后二次进攻链"),
    "goal_line_extreme_save_chain": ("险情链", "门线极限救险链"),
    "throw_in_build_up_chain": ("特殊链", "手抛球发动进攻链"),
    "own_goal_causal_chain": ("特殊链", "乌龙球致因链"),
    "keeper_spill_danger_chain": ("特殊链", "门将脱手致险链"),
    "deflection_goal_chain": ("特殊链", "折射/变线入网链"),
    "quick_restart_set_piece_chain": ("特殊链", "快发定位球链"),
}


def norm_type(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    key = s.lower().replace(" ", "_")
    return _TYPE_NORM.get(key) or _TYPE_NORM.get(s) or key


def fanedit_to_timeline(events: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i, e in enumerate(events):
        t = e.get("event_time_sec")
        if t is None:
            continue
        typ = norm_type(e.get("type") or e.get("type_zh"))
        if not typ:
            continue
        eid = e.get("event_id")
        if not isinstance(eid, str) or not eid:
            continue
        t_ms = int(float(t) * 1000)
        t0 = e.get("start_sec")
        t1 = e.get("end_sec")
        out.append(
            {
                "event_id": eid,
                "type": typ,
                "t_ms": t_ms,
                "t0_ms": int(float(t0) * 1000) if t0 is not None else t_ms,
                "t1_ms": int(float(t1) * 1000) if t1 is not None else t_ms,
                "order": i,
                "source": "fanedit",
            }
        )
    out.sort(key=lambda x: (x["t_ms"], x["order"]))
    return out


def project_chain(
    chain: Dict[str, Any],
    *,
    match_id: str,
    video_id: str,
    duration_sec: float,
    event_catalog: Dict[str, Dict[str, Any]],
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    tid = str(chain.get("template_id") or "")
    pair = TEMPLATE_TO_FANEDIT.get(tid)
    if not pair:
        return None, f"unmapped_template:{tid}"
    ids = [str(x) for x in (chain.get("event_ids") or []) if x]
    if not ids:
        return None, "empty_event_ids"
    # ensure FanEdit-qualified ids
    mapped: List[str] = []
    for eid in ids:
        full = eid if eid.startswith(video_id + ":E:") else f"{video_id}:E:{eid}"
        ev = event_catalog.get(full)
        if not ev or ev.get("video_id") != video_id:
            return None, f"bad_event:{eid}"
        mapped.append(full)
    lo = float(chain.get("t0_ms") or 0) / 1000.0
    hi = float(chain.get("t1_ms") or 0) / 1000.0
    if not (0 <= lo < hi):
        return None, "bad_interval"
    # clamp tiny float overshoot
    if hi > duration_sec:
        if hi - duration_sec < 0.05:
            hi = duration_sec
        else:
            return None, "interval_past_duration"
    if hi > duration_sec or lo >= hi:
        return None, "interval_past_duration"
    return (
        {
            "match_id": match_id,
            "category": pair[0],
            "subtype": pair[1],
            "video_id": video_id,
            "start_sec": lo,
            "end_sec": hi,
            "event_ids": mapped,
            "template_id": tid,
        },
        None,
    )


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--benchmark-dir",
        type=Path,
        default=Path(
            "/data2/lpy1/worktrees/migu-sportscausal-template-gen/benchmark/fanedit/v1.1.1-d-review"
        ),
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / "reports" / "fanedit_causal_11_23",
    )
    ap.add_argument("--limit", type=int, default=0, help="optional max videos (0=all)")
    ap.add_argument("--tiou", type=float, default=0.5)
    ap.add_argument("--exclude-known-dev", action="store_true")
    args = ap.parse_args()

    bench = args.benchmark_dir
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)

    inputs = read_jsonl(bench / "event_inputs.jsonl")
    events_cat = {e["event_id"]: e for e in read_jsonl(bench / "atomic_events.jsonl")}
    taxonomy = json.loads((bench / "taxonomy.json").read_text(encoding="utf-8"))["causal"]
    allowed = {(c, s) for c, ss in taxonomy.items() for s in ss}
    for pair in TEMPLATE_TO_FANEDIT.values():
        if pair not in allowed:
            raise SystemExit(f"mapping not in taxonomy: {pair}")

    videos = [v for v in inputs if v.get("causal_eval_source")]
    if args.limit > 0:
        videos = videos[: args.limit]

    adapter = AlgoStripAdapter(profile_name="production", use_llm=False, use_sliding_recall=True)
    preds: List[Dict[str, Any]] = []
    drops: List[Dict[str, Any]] = []
    per_video = []
    t_all = time.time()

    for i, v in enumerate(videos):
        vid = v["video_id"]
        mid = v["match_id"]
        dur = float(v["duration_sec"])
        tl = fanedit_to_timeline(v.get("events") or [])
        t0 = time.time()
        chains = adapter.predict(tl, match_id=vid) if tl else []
        kept = 0
        for c in chains:
            row, reason = project_chain(
                c,
                match_id=mid,
                video_id=vid,
                duration_sec=dur,
                event_catalog=events_cat,
            )
            if row is None:
                drops.append({"video_id": vid, "reason": reason, "chain": c})
            else:
                # strip diagnostic field before scoring
                score_row = {k: row[k] for k in ("match_id", "category", "subtype", "video_id", "start_sec", "end_sec", "event_ids")}
                preds.append(score_row)
                kept += 1
        per_video.append(
            {
                "video_id": vid,
                "match_id": mid,
                "n_timeline": len(tl),
                "n_strip": len(chains),
                "n_projected": kept,
                "sec": round(time.time() - t0, 3),
                "templates": dict(Counter(str(c.get("template_id") or "") for c in chains)),
            }
        )
        if (i + 1) % 10 == 0 or i == 0:
            print(f"[{i+1}/{len(videos)}] {vid} strip={len(chains)} proj={kept}", flush=True)

    pred_path = out / "causal_predictions.jsonl"
    write_jsonl(pred_path, preds)
    (out / "drop_audit.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in drops),
        encoding="utf-8",
    )
    (out / "per_video.json").write_text(
        json.dumps(per_video, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # score with FanEdit evaluate.py
    sys.path.insert(0, str(bench))
    import evaluate as fanedit_eval  # type: ignore

    scores = fanedit_eval.evaluate(
        str(bench),
        "causal",
        preds,
        threshold=args.tiou,
        exclude_known_dev=args.exclude_known_dev,
    )
    scores["run"] = {
        "algo": "11.23casual_chain AlgoStripAdapter production rule-only",
        "benchmark_dir": str(bench),
        "n_videos": len(videos),
        "n_predictions": len(preds),
        "n_dropped": len(drops),
        "elapsed_sec": round(time.time() - t_all, 2),
        "tiou": args.tiou,
        "exclude_known_dev": args.exclude_known_dev,
        "drop_reasons": dict(Counter(d["reason"].split(":")[0] for d in drops)),
    }
    score_path = out / "causal_scores.json"
    score_path.write_text(json.dumps(scores, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                k: scores[k]
                for k in (
                    "predictions",
                    "references",
                    "precision",
                    "recall",
                    "f1",
                    "type_accuracy_on_location_matches",
                    "exact_ordered_event_match_recall",
                    "mean_tiou_on_typed_matches",
                    "mean_event_set_f1_on_typed_matches",
                    "typed_matches",
                    "location_matched",
                )
                if k in scores
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"wrote {pred_path}", flush=True)
    print(f"wrote {score_path}", flush=True)


if __name__ == "__main__":
    main()
