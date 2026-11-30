#!/usr/bin/env python3
"""把 FanEdit event_inputs + causal_chains 建成 11.23 datasets/ 结构，供 eval_offline/online_strip 使用。

不改算法；不调用 FanEdit evaluate.py。默认写出 datasets_fanedit/，避免覆盖交付_out 集。
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]

CAT_ZH_TO_EN = {
    "结果链": "outcome",
    "修正链": "correction",
    "险情链": "danger",
    "特殊链": "special",
}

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


def norm_type(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    key = s.lower().replace(" ", "_")
    return _TYPE_NORM.get(key) or _TYPE_NORM.get(s) or key


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def safe_id(s: str) -> str:
    return re.sub(r"[^\w\-.]+", "_", s)[:80]


def atom_to_timeline_event(e: Dict[str, Any], order: int) -> Optional[Dict[str, Any]]:
    t = e.get("event_time_sec")
    if t is None:
        return None
    typ = norm_type(e.get("type") or e.get("type_zh"))
    if not typ:
        return None
    t_ms = int(float(t) * 1000)
    t0 = e.get("start_sec")
    t1 = e.get("end_sec")
    return {
        "event_id": e.get("event_id") or f"e{order:04d}",
        "type": typ,
        "type_raw": e.get("type") or "",
        "t_ms": t_ms,
        "t0_ms": int(float(t0) * 1000) if t0 is not None else t_ms,
        "t1_ms": int(float(t1) * 1000) if t1 is not None else t_ms,
        "order": order,
    }


def chain_to_strip_gold(
    ch: Dict[str, Any],
    events_by_id: Dict[str, Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    cat_zh = str(ch.get("category") or "")
    cat = CAT_ZH_TO_EN.get(cat_zh)
    if not cat:
        return None
    evs: List[Dict[str, Any]] = []
    for i, eid in enumerate(ch.get("event_ids") or []):
        src = events_by_id.get(eid)
        if not src:
            continue
        row = atom_to_timeline_event(src, i)
        if row:
            # keep short id for readability; full id still in event_id
            evs.append(row)
    if len(evs) < 2:
        return None
    evs.sort(key=lambda x: (x["t_ms"], x["order"]))
    for i, e in enumerate(evs):
        e["order"] = i
    t0 = int(float(ch["start_sec"]) * 1000)
    t1 = int(float(ch["end_sec"]) * 1000)
    if t1 <= t0:
        t0, t1 = evs[0]["t_ms"], evs[-1]["t_ms"]
    if t1 <= t0:
        return None
    return {
        "annotation_id": ch.get("chain_id") or f"ann_{len(evs)}",
        "match_id": ch["match_id"],
        "video_id": ch.get("video_id"),
        "chain_category": cat,
        "chain_category_zh": cat_zh,
        "chain_subtype": ch.get("subtype") or "",
        "t0_ms": t0,
        "t1_ms": t1,
        "anchor_t_ms": (t0 + t1) // 2,
        "first_event": evs[0]["type"],
        "last_event": evs[-1]["type"],
        "events": evs,
        "task": "strip",
        "source": "fanedit_causal_chains",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--benchmark-dir",
        type=Path,
        default=Path(
            "/data2/lpy1/worktrees/migu-sportscausal-template-gen/benchmark/fanedit/v1.1.1-d-review"
        ),
    )
    ap.add_argument("--out-dir", type=Path, default=ROOT / "datasets_fanedit")
    ap.add_argument(
        "--exclude-known-dev",
        action="store_true",
        default=True,
        help="exclude FanEdit known_development matches (default on)",
    )
    ap.add_argument("--include-known-dev", action="store_true", help="keep known_development matches")
    args = ap.parse_args()
    exclude_dev = not args.include_known_dev

    bench = args.benchmark_dir
    out = args.out_dir
    if out.exists():
        # replace cleanly
        import shutil

        shutil.rmtree(out)
    matches_dir = out / "matches"
    matches_dir.mkdir(parents=True)

    videos = {v["video_id"]: v for v in read_jsonl(bench / "event_inputs.jsonl")}
    atoms = {e["event_id"]: e for e in read_jsonl(bench / "atomic_events.jsonl")}
    match_meta = {m["match_id"]: m for m in read_jsonl(bench / "matches.jsonl")}
    chains = read_jsonl(bench / "causal_chains.jsonl")

    by_video: Dict[str, List[Dict[str, Any]]] = {}
    skipped = Counter()
    for ch in chains:
        mid = ch["match_id"]
        meta = match_meta.get(mid) or {}
        if exclude_dev and meta.get("development_exposure") == "known_development":
            skipped["known_development"] += 1
            continue
        vid = ch["video_id"]
        v = videos.get(vid)
        if not v or not v.get("causal_eval_source"):
            skipped["non_scoring_or_missing_video"] += 1
            continue
        gold = chain_to_strip_gold(ch, atoms)
        if not gold:
            skipped["bad_chain"] += 1
            continue
        by_video.setdefault(vid, []).append(gold)

    index_matches = []
    strip_all = []
    for vid, golds in sorted(by_video.items()):
        v = videos[vid]
        mid = v["match_id"]
        sid = safe_id(vid)
        mdir = matches_dir / sid
        mdir.mkdir(parents=True, exist_ok=True)

        timeline = []
        for i, e in enumerate(v.get("events") or []):
            row = atom_to_timeline_event(e, i)
            if row:
                timeline.append(row)
        timeline.sort(key=lambda x: (x["t_ms"], x["order"]))
        for i, e in enumerate(timeline):
            e["order"] = i

        (mdir / "timeline.json").write_text(
            json.dumps(
                {
                    "match_id": mid,
                    "video_id": vid,
                    "events": timeline,
                    "source": "fanedit_event_inputs",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (mdir / "strip_gold.json").write_text(
            json.dumps(golds, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        # empty highlight placeholders so highlight evals can skip cleanly
        empty_hl = {"stats": {"rule": "fanedit_no_highlight_build"}, "chains": []}
        for name in (
            "highlight_gold.json",
            "highlight_gold_no_t2.json",
            "highlight_gold_with_t2.json",
        ):
            (mdir / name).write_text(
                json.dumps(empty_hl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

        strip_all.extend(golds)
        index_matches.append(
            {
                "stem": vid,
                "safe_id": sid,
                "match_id": mid,
                "video_id": vid,
                "n_timeline_events": len(timeline),
                "n_strip_gold": len(golds),
                "n_highlight_gold_no_t2": 0,
                "n_highlight_gold_with_t2": 0,
                "dir": f"datasets_fanedit/matches/{sid}",
            }
        )

    index = {
        "summary": {
            "source": "fanedit",
            "benchmark_dir": str(bench),
            "exclude_known_dev": exclude_dev,
            "n_matches": len(index_matches),
            "n_strip_gold": len(strip_all),
            "skipped": dict(skipped),
            "category_counts": dict(
                Counter(g["chain_category"] for g in strip_all)
            ),
        },
        "matches": index_matches,
    }
    (out / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "strip_gold.jsonl").write_text(
        "".join(json.dumps(g, ensure_ascii=False) + "\n" for g in strip_all),
        encoding="utf-8",
    )
    print(json.dumps(index["summary"], ensure_ascii=False, indent=2))
    print(f"wrote {out}", flush=True)


if __name__ == "__main__":
    main()
