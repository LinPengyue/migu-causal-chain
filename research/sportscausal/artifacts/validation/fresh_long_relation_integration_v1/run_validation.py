#!/usr/bin/env python3
"""Zero-HTTP validation for fresh-entry long-relation integration (b0b82f7).

Reuses frozen Evidence / R2a.4 / R2bc / R3 inputs only. No enrich, strip,
paid Story Agent, or video render. Does not modify algorithms.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import traceback
from copy import deepcopy
from pathlib import Path

import run_fresh_v3r_general as entry
import r3_story_pipeline
import r3_legacy_agent_adapter as adapter
from template_graph import read, write

SC = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
GEN = OUT / "generated"
CMP = OUT / "compare"
ALGO = SC.parents[1] / "11.20sstory_chain" / "algo"


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha_obj(obj) -> str:
    return hashlib.sha256(canon(obj).encode()).hexdigest()


def load_r3_story(folder: Path) -> dict:
    story = {
        "story_graph": read(folder / "story_graph.json"),
        "materials": read(folder / "materials.json"),
        "initial_edl": read(folder / "initial_edl.json"),
        "context_pool": read(folder / "context_pool.json"),
        "observation_tasks": read(folder / "observation_tasks.json"),
        "story_diagnostics": read(folder / "story_diagnostics.json"),
        "legacy_seed": read(folder / "legacy_seed_metadata.json"),
    }
    sel = folder / "selection_report.json"
    if sel.exists():
        story["selection_report"] = read(sel)
    return story


def pack_from_r3_dir(r3_dir: Path) -> dict:
    summary = read(r3_dir / "summary.json")
    stories = {}
    for folder in sorted(p for p in r3_dir.iterdir() if p.is_dir() and (p / "story_graph.json").exists()):
        story = load_r3_story(folder)
        stories[story["story_graph"]["story_id"]] = story
    obs = read(r3_dir / "observation_tasks.json")
    tasks = obs["tasks"] if isinstance(obs, dict) and "tasks" in obs else obs
    return {
        "schema": "sportscausal_r3_pack_v1",
        "video_id": summary["video_id"],
        "input_tier": summary["input_tier"],
        "stories": stories,
        "template_counts": deepcopy(summary["template_counts"]),
        "observation_tasks": deepcopy(tasks),
        "http_calls": 0,
        "quality_verified": False,
        "first_live_verified": False,
        "release_authorized": False,
    }


def story_fingerprint(story: dict) -> dict:
    return {
        "story_id": story["story_graph"]["story_id"],
        "template_id": story["story_graph"]["template_id"],
        "operator": story["story_graph"]["operator"],
        "subjects": story["story_graph"]["subjects"],
        "event_member_ids": sorted({
            eid
            for node in story["story_graph"]["nodes"]
            for eid in node.get("event_ids", [])
        }),
        "edl_sha256": sha_obj(story["initial_edl"]),
        "graph_sha256": sha_obj(story["story_graph"]),
        "legacy_seed": story.get("legacy_seed"),
        "n_segments": len(story["initial_edl"]),
        "duration_sec": round(sum(r["media_out"] - r["media_in"] for r in story["initial_edl"]), 6),
    }


def main():
    t_wall0 = time.perf_counter()
    GEN.mkdir(parents=True, exist_ok=True)
    CMP.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []
    stage_times = {}
    http_calls = 0

    def ok(name, cond, detail=None):
        checks.append({"check": name, "pass": bool(cond), "detail": detail})
        if not cond:
            errors.append({"check": name, "detail": detail})

    # ---------------- B frozen integrate + R3 + adapter ----------------
    t0 = time.perf_counter()
    evidence = read(
        SC / "artifacts/stage1_2_evidence_preflight_20261125/B_osasuna_celta/keeper_rescue/evidence.json"
    )
    graph = read(SC / "artifacts/v3r_general_r2a4_preflight/B/relation_graph.json")
    bc = deepcopy(read(SC / "artifacts/B_set_piece_recovery_v1/07_r2bc/anchor_pack.json"))
    obs_doc = read(SC / "artifacts/B_set_piece_recovery_v1/07_r2bc/observation_tasks.json")
    if not bc.get("observation_tasks"):
        bc["observation_tasks"] = obs_doc["tasks"] if "tasks" in obs_doc else obs_doc

    local = bc["results"]["set_piece_breakthrough"]["candidates"]
    local_ids = [c["candidate_id"] for c in local]
    ok("B.r2bc_local_count_2", len(local_ids) == 2, local_ids)
    ok(
        "B.r2bc_local_ids",
        set(local_ids) == {"set_piece_breakthrough:1", "set_piece_breakthrough:2"},
        local_ids,
    )

    rec_r3 = SC / "artifacts/B_set_piece_recovery_v1/08_r3"
    pack = pack_from_r3_dir(rec_r3)
    for sid in local_ids:
        ok(f"B.local_story_present_before::{sid}", sid in pack["stories"])

    other_before = {
        sid: deepcopy(story)
        for sid, story in pack["stories"].items()
        if story["story_graph"]["template_id"] != "set_piece_breakthrough"
    }
    other_fp_before = {sid: story_fingerprint(story) for sid, story in other_before.items()}
    local_bc_before = deepcopy(bc["results"]["set_piece_breakthrough"])
    local_disk_before = {
        sid: {
            "graph": sha_file(rec_r3 / sid.replace(":", "__") / "story_graph.json"),
            "edl": sha_file(rec_r3 / sid.replace(":", "__") / "initial_edl.json"),
        }
        for sid in local_ids
    }

    discovery, promo = entry.integrate_long_relation(evidence, graph, bc, pack)
    stage_times["b_integrate_long_relation_sec"] = round(time.perf_counter() - t0, 6)
    http_calls += int(promo.get("http_calls") or 0)
    ok("B.integrate_http_0", promo.get("http_calls") == 0, promo.get("http_calls"))

    frozen_disc = read(SC / "artifacts/B_set_piece_long_discovery_v1/long_relation_discovery.json")
    write(GEN / "long_relation_discovery.json", discovery)
    write(GEN / "long_relation_promotion.json", promo)
    ok("B.long_count_1", len(discovery["candidates"]) == 1, len(discovery["candidates"]))
    ok(
        "B.long_id",
        bool(discovery["candidates"])
        and discovery["candidates"][0]["candidate_id"] == "set_piece_breakthrough:long:1",
        [c["candidate_id"] for c in discovery["candidates"]],
    )
    ok("B.discovery_equals_frozen", canon(discovery) == canon(frozen_disc), {
        "new": sha_obj(discovery),
        "frozen": sha_obj(frozen_disc),
    })
    write(
        CMP / "discovery_new_vs_frozen.json",
        {
            "equal": canon(discovery) == canon(frozen_disc),
            "new_sha256": sha_obj(discovery),
            "frozen_sha256": sha_obj(frozen_disc),
            "promo": promo,
        },
    )

    ok("B.local_r2bc_object_unmodified", bc["results"]["set_piece_breakthrough"] == local_bc_before)
    ok(
        "B.local_r2bc_disk_unmodified",
        all(
            sha_file(rec_r3 / sid.replace(":", "__") / "story_graph.json")
            == local_disk_before[sid]["graph"]
            and sha_file(rec_r3 / sid.replace(":", "__") / "initial_edl.json")
            == local_disk_before[sid]["edl"]
            for sid in local_ids
        ),
    )
    ok("B.consumed_both_locals", set(promo["consumed_local_ids"]) == set(local_ids), promo)
    ok("B.retained_local_empty", promo["retained_local_ids"] == [], promo["retained_local_ids"])
    ok("B.long_in_final_pack", "set_piece_breakthrough:long:1" in pack["stories"])
    ok(
        "B.locals_removed_from_final_pack_only",
        not any(sid in pack["stories"] for sid in local_ids),
        sorted(pack["stories"]),
    )
    ok(
        "B.template_count_set_piece_1",
        pack["template_counts"].get("set_piece_breakthrough") == 1,
        pack["template_counts"],
    )

    for sid, before in other_before.items():
        ok(
            f"B.other_template_unchanged::{sid}",
            sid in pack["stories"] and pack["stories"][sid] == before,
            other_fp_before[sid],
        )

    long_story = pack["stories"]["set_piece_breakthrough:long:1"]
    new_edl = long_story["initial_edl"]
    frozen_edl = read(
        SC / "artifacts/B_set_piece_long_preview_v1/08_r3_long_preview/initial_edl.json"
    )
    write(GEN / "initial_edl.json", new_edl)
    write(GEN / "story_graph.json", long_story["story_graph"])
    for key in (
        "materials",
        "context_pool",
        "observation_tasks",
        "story_diagnostics",
        "selection_report",
    ):
        if key in long_story and long_story[key] is not None:
            write(GEN / f"{key}.json", long_story[key])
    write(GEN / "legacy_seed_metadata.json", long_story["legacy_seed"])

    dur = round(sum(s["media_out"] - s["media_in"] for s in new_edl), 3)
    n_seg = len(new_edl)
    n_sem = sum(
        1
        for n in long_story["story_graph"]["nodes"]
        if n.get("node_type") == "anchor" and n.get("required")
    )
    ok("B.edl_equals_frozen_preview", canon(new_edl) == canon(frozen_edl), {
        "new": sha_obj(new_edl),
        "frozen": sha_obj(frozen_edl),
    })
    ok("B.edl_segments_5", n_seg == 5, n_seg)
    ok("B.edl_duration_39_441", abs(dur - 39.441) < 1e-9, dur)
    ok("B.semantic_anchors_4", n_sem == 4, n_sem)
    write(
        CMP / "edl_new_vs_frozen.json",
        {
            "equal": canon(new_edl) == canon(frozen_edl),
            "n_segments": n_seg,
            "duration_sec": dur,
            "semantic_anchors": n_sem,
            "new_sha256": sha_obj(new_edl),
            "frozen_sha256": sha_obj(frozen_edl),
        },
    )

    t0 = time.perf_counter()
    r3_out = GEN / "08_r3"
    if r3_out.exists():
        shutil.rmtree(r3_out)
    r3_story_pipeline.write_pack(r3_out, pack, legacy={})
    if long_story.get("selection_report") is not None:
        write(
            r3_out / "set_piece_breakthrough__long__1" / "selection_report.json",
            long_story["selection_report"],
        )
    stage_times["b_write_pack_sec"] = round(time.perf_counter() - t0, 6)

    # Adapter + original P1 prep (api=None)
    t0 = time.perf_counter()
    events_path = Path(
        "/data2/lpy1/_story_va_outputs/v3/plan2/full_e2e_B_strict_lin_20261108_095704/"
        "01_to_04_fresh_v3r/01_enrich/events_enriched.json"
    )
    adapter_out = GEN / "09_adapter"
    if adapter_out.exists():
        shutil.rmtree(adapter_out)
    story_dir = r3_out / "set_piece_breakthrough__long__1"
    bundle, events = adapter.load_adapter(
        story_dir,
        SC / "artifacts/stage1_2_evidence_preflight_20261125/B_osasuna_celta/keeper_rescue/evidence.json",
        events_path,
        seed="r3",
    )
    adapter_out.mkdir(parents=True, exist_ok=False)
    write(adapter_out / "story_plan.json", bundle["plan"])
    write(adapter_out / "candidate_edl.json", bundle["edl"])
    write(adapter_out / "adapter_bundle.json", bundle)
    preflight = adapter.prepare_original_p1(bundle, events, adapter_out, ALGO)
    adapter_report = {
        "schema": adapter.SCHEMA,
        "status": "ADAPTER_PREPARED_ZERO_HTTP",
        "video_id": bundle["graph"]["video_id"],
        "story_id": bundle["graph"]["story_id"],
        "seed_basis": bundle["seed_basis"],
        "n_segments": len(bundle["edl"]),
        "duration_sec": bundle["duration_sec"],
        "n_anchor_bindings": len(bundle["anchor_bindings"]),
        "n_observation_tasks": len(bundle["observation_tasks"]),
        "annotated_nonlive_overlaps": bundle["annotated_nonlive_overlaps"],
        "input_hashes": bundle["input_hashes"],
        "original_p1": preflight,
        "first_live_verified": False,
        "release_authorized": False,
    }
    write(adapter_out / "report.json", adapter_report)
    stage_times["b_adapter_and_p1_sec"] = round(time.perf_counter() - t0, 6)
    http_calls += int(preflight.get("http_calls") or 0)
    ok("B.adapter_http_0", preflight.get("http_calls") == 0, preflight.get("http_calls"))

    frozen_cedl = read(SC / "artifacts/B_set_piece_long_preview_v1/09_adapter/candidate_edl.json")
    frozen_plan = read(SC / "artifacts/B_set_piece_long_preview_v1/09_adapter/story_plan.json")
    frozen_pool = read(
        SC / "artifacts/B_set_piece_long_preview_v1/09_adapter/original_p1/story_first_pool.json"
    )
    frozen_report = read(SC / "artifacts/B_set_piece_long_preview_v1/09_adapter/report.json")

    new_roles = [(r["segment_id"], r.get("role"), bool(r.get("story_anchor"))) for r in bundle["edl"]]
    frozen_roles = [(r["segment_id"], r.get("role"), bool(r.get("story_anchor"))) for r in frozen_cedl]
    ok("B.adapter_roles_match_frozen", new_roles == frozen_roles, {"new": new_roles, "frozen": frozen_roles})

    new_goal_roles = [r for r in new_roles if r[1] and "goal_action" in r[1]]
    frozen_goal_roles = [r for r in frozen_roles if r[1] and "goal_action" in r[1]]
    ok("B.adapter_goal_anchors_match", new_goal_roles == frozen_goal_roles, new_goal_roles)

    def interval_scope(pool):
        return [
            {
                "interval_id": iv["interval_id"],
                "from_segment_id": iv["from_segment_id"],
                "to_segment_id": iv["to_segment_id"],
                "from_role": iv["scope"]["from_role"],
                "to_role": iv["scope"]["to_role"],
                "source_interval_sec": iv["scope"]["source_interval_sec"],
            }
            for iv in pool["intervals"]
        ]

    new_intervals = interval_scope(
        {
            "intervals": preflight["intervals"]
            if isinstance(preflight.get("intervals"), list)
            else read(adapter_out / "original_p1" / "story_first_pool.json")["intervals"]
        }
    )
    # prepare_original_p1 returns intervals list directly
    if preflight.get("intervals") and isinstance(preflight["intervals"][0], dict):
        new_intervals = interval_scope({"intervals": preflight["intervals"]})
    frozen_intervals = interval_scope(frozen_pool)
    ok("B.p1_interval_count_3", len(new_intervals) == 3, len(new_intervals))
    ok("B.p1_intervals_match_frozen", new_intervals == frozen_intervals, {
        "new": new_intervals,
        "frozen": frozen_intervals,
    })

    # Event membership in adapted EDL
    new_events = [sorted(r.get("event_ids") or []) for r in bundle["edl"]]
    frozen_events = [sorted(r.get("event_ids") or []) for r in frozen_cedl]
    ok("B.adapter_event_members_match", new_events == frozen_events, {
        "new": new_events,
        "frozen": frozen_events,
    })

    write(
        CMP / "adapter_new_vs_frozen.json",
        {
            "roles_equal": new_roles == frozen_roles,
            "goal_roles_equal": new_goal_roles == frozen_goal_roles,
            "p1_intervals_equal": new_intervals == frozen_intervals,
            "event_members_equal": new_events == frozen_events,
            "candidate_edl_equal": canon(bundle["edl"]) == canon(frozen_cedl),
            "plan_essential_equal": canon(bundle["plan"].get("a_story_template_context"))
            == canon(frozen_plan.get("a_story_template_context")),
            "new_roles": new_roles,
            "frozen_roles": frozen_roles,
            "new_p1_intervals": new_intervals,
            "frozen_p1_intervals": frozen_intervals,
            "frozen_report_status": frozen_report.get("status"),
        },
    )

    # Fallback: single local retained
    t0 = time.perf_counter()
    one_bc = deepcopy(bc)
    one_bc["results"]["set_piece_breakthrough"]["candidates"] = local[:1]
    one_id = local[0]["candidate_id"]
    one_pack = {
        "stories": {
            one_id: deepcopy(load_r3_story(rec_r3 / one_id.replace(":", "__"))),
            **{sid: deepcopy(story) for sid, story in other_before.items()},
        },
        "template_counts": {
            "set_piece_breakthrough": 1,
            **{
                tid: cnt
                for tid, cnt in pack_from_r3_dir(rec_r3)["template_counts"].items()
                if tid != "set_piece_breakthrough"
            },
        },
    }
    # Fix counts for present stories
    one_pack["template_counts"] = {}
    for story in one_pack["stories"].values():
        tid = story["story_graph"]["template_id"]
        one_pack["template_counts"][tid] = one_pack["template_counts"].get(tid, 0) + 1
    one_before = deepcopy(one_pack)
    d1, a1 = entry.integrate_long_relation(evidence, graph, one_bc, one_pack)
    stage_times["b_fallback_single_local_sec"] = round(time.perf_counter() - t0, 6)
    ok("B.fallback_no_long", d1["candidates"] == [], d1["candidates"])
    ok("B.fallback_retain_local", a1["retained_local_ids"] == [one_id], a1)
    ok("B.fallback_pack_unchanged", one_pack == one_before)

    # ---------------- A/B/C compatibility ----------------
    t0 = time.perf_counter()
    compat = {}
    targets = [
        ("A_compat", SC / "artifacts/fresh_v3r_compatibility_v1/A/r3", None, None, None),
        ("B_compat", SC / "artifacts/fresh_v3r_compatibility_v1/B/r3", None, None, None),
        (
            "C_fresh",
            SC / "artifacts/v3r_general_C_levante_rayo/fresh_general_v1/08_r3",
            SC / "artifacts/v3r_general_C_levante_rayo/fresh_general_v1/04_evidence/evidence.json",
            SC / "artifacts/v3r_general_C_levante_rayo/fresh_general_v1/06_r2a4/relation_graph.json",
            SC / "artifacts/v3r_general_C_levante_rayo/fresh_general_v1/07_r2bc/anchor_pack.json",
        ),
        (
            "FRA_fresh",
            SC / "artifacts/v3r_general_FRA_france_australia/fresh_general_v1/08_r3",
            SC / "artifacts/v3r_general_FRA_france_australia/fresh_general_v1/04_evidence/evidence.json",
            SC / "artifacts/v3r_general_FRA_france_australia/fresh_general_v1/06_r2a4/relation_graph.json",
            SC / "artifacts/v3r_general_FRA_france_australia/fresh_general_v1/07_r2bc/anchor_pack.json",
        ),
        (
            "CRO_fresh",
            SC / "artifacts/v3r_general_CRO_croatia_canada/fresh_general_v1/08_r3",
            SC / "artifacts/v3r_general_CRO_croatia_canada/fresh_general_v1/04_evidence/evidence.json",
            SC / "artifacts/v3r_general_CRO_croatia_canada/fresh_general_v1/06_r2a4/relation_graph.json",
            SC / "artifacts/v3r_general_CRO_croatia_canada/fresh_general_v1/07_r2bc/anchor_pack.json",
        ),
    ]

    for label, r3_dir, ev_path, graph_path, bc_path in targets:
        entry_doc = {
            "label": label,
            "r3_dir": str(r3_dir),
            "exists": r3_dir.is_dir(),
        }
        if not r3_dir.is_dir():
            ok(f"compat.{label}.r3_dir_exists", False, str(r3_dir))
            compat[label] = entry_doc
            continue
        pack_c = pack_from_r3_dir(r3_dir)
        before_fp = {
            sid: story_fingerprint(story)
            for sid, story in pack_c["stories"].items()
            if story["story_graph"]["template_id"] != "set_piece_breakthrough"
        }
        before_set_piece = {
            sid: story_fingerprint(story)
            for sid, story in pack_c["stories"].items()
            if story["story_graph"]["template_id"] == "set_piece_breakthrough"
        }
        summary = read(r3_dir / "summary.json")
        entry_doc["template_counts_before"] = summary["template_counts"]
        entry_doc["story_ids_before"] = sorted(pack_c["stories"])
        entry_doc["non_set_piece_fingerprints_before"] = before_fp
        entry_doc["set_piece_fingerprints_before"] = before_set_piece

        if ev_path and graph_path and bc_path and Path(bc_path).exists():
            ev_c = read(ev_path)
            g_c = read(graph_path)
            bc_c = deepcopy(read(bc_path))
            if not bc_c.get("observation_tasks"):
                obs_c = read(Path(bc_path).parent / "observation_tasks.json")
                bc_c["observation_tasks"] = obs_c["tasks"] if "tasks" in obs_c else obs_c
            # Only run integrate when set_piece present in bc results
            if "set_piece_breakthrough" in bc_c.get("results", {}):
                n_local = len(bc_c["results"]["set_piece_breakthrough"]["candidates"])
                entry_doc["r2bc_local_set_piece"] = n_local
                # Ensure pack has local stories required by integrate checks
                local_ids_c = [
                    c["candidate_id"]
                    for c in bc_c["results"]["set_piece_breakthrough"]["candidates"]
                ]
                missing = [sid for sid in local_ids_c if sid not in pack_c["stories"]]
                if missing:
                    entry_doc["skipped_reason"] = "pack_missing_local_stories"
                    entry_doc["missing"] = missing
                    ok(f"compat.{label}.pack_has_locals", False, missing)
                else:
                    before_pack = deepcopy(pack_c)
                    disc_c, promo_c = entry.integrate_long_relation(ev_c, g_c, bc_c, pack_c)
                    entry_doc["discovery_n"] = len(disc_c["candidates"])
                    entry_doc["promo"] = promo_c
                    http_calls += int(promo_c.get("http_calls") or 0)
                    if not disc_c["candidates"]:
                        ok(
                            f"compat.{label}.no_long_keeps_locals",
                            set(promo_c["retained_local_ids"]) == set(local_ids_c)
                            and pack_c == before_pack,
                            promo_c,
                        )
                    else:
                        # Long formed: non-set_piece unchanged; locals consumed from pack
                        for sid, fp in before_fp.items():
                            ok(
                                f"compat.{label}.other_unchanged::{sid}",
                                sid in pack_c["stories"]
                                and story_fingerprint(pack_c["stories"][sid]) == fp,
                                fp,
                            )
                        ok(
                            f"compat.{label}.locals_not_deleted_on_disk",
                            all(
                                (r3_dir / sid.replace(":", "__") / "story_graph.json").exists()
                                for sid in local_ids_c
                            ),
                        )
                    write(GEN / f"compat_{label}_discovery.json", disc_c)
                    write(GEN / f"compat_{label}_promotion.json", promo_c)
            else:
                entry_doc["skipped_reason"] = "no_set_piece_in_bc"
        else:
            # Compatibility packs without re-integrable bc: assert frozen non-set_piece inventory
            entry_doc["mode"] = "frozen_inventory_only"
            ok(
                f"compat.{label}.frozen_pack_readable",
                bool(pack_c["stories"]) or summary["template_counts"] is not None,
            )

        # Always record whether non-set_piece IDs/EDL fingerprints are stable vs frozen dir
        after_fp = {
            sid: story_fingerprint(load_r3_story(r3_dir / sid.replace(":", "__")))
            for sid in before_fp
        }
        ok(
            f"compat.{label}.frozen_non_set_piece_disk_stable",
            after_fp == before_fp,
            {
                "changed": [
                    sid for sid in before_fp if after_fp.get(sid) != before_fp[sid]
                ]
            },
        )
        compat[label] = entry_doc

    stage_times["compat_abc_sec"] = round(time.perf_counter() - t0, 6)

    # Expected template inventory for A/B compat (7+ classes excluding set_piece zeros)
    for label in ("A_compat", "B_compat"):
        counts = compat[label].get("template_counts_before") or {}
        non_sp = {k: v for k, v in counts.items() if k != "set_piece_breakthrough"}
        ok(f"compat.{label}.has_non_set_piece_templates", len(non_sp) >= 7, non_sp)

    wall = round(time.perf_counter() - t_wall0, 6)
    stage_times["wall_sec"] = wall

    audit = {
        "schema": "sportscausal_fresh_long_relation_integration_audit_v1",
        "git_head_expected": "b0b82f70f0efd77a898da8759e7360e1c14d88ca",
        "git_head_actual": Path(SC.parents[1]).joinpath(".git").exists()
        and __import__("subprocess").check_output(
            ["git", "-C", str(SC.parents[1]), "rev-parse", "HEAD"], text=True
        ).strip(),
        "http_calls": http_calls,
        "api_cost_usd": 0.0,
        "video_render": False,
        "algo_modified": False,
        "checks": checks,
        "n_pass": sum(1 for c in checks if c["pass"]),
        "n_fail": sum(1 for c in checks if not c["pass"]),
        "errors": errors,
        "compat": compat,
        "b_promo": promo,
        "stage_times": stage_times,
    }
    write(OUT / "INTEGRATION_AUDIT.json", audit)

    runtime = {
        "schema": "sportscausal_fresh_long_relation_integration_runtime_v1",
        "http_calls": http_calls,
        "api_cost_usd": 0.0,
        "video_render": False,
        "stage_timings_sec": stage_times,
        "pytest_log": "pytest.log",
        "note": "Only measured stages recorded; no estimates.",
    }
    write(OUT / "RUNTIME_PROFILE.json", runtime)

    # Markdown report
    lines = [
        "# Fresh long-relation integration validation",
        "",
        f"- git: `{audit['git_head_actual']}` (expected `b0b82f7…`)",
        f"- pytest: see `pytest.log`",
        f"- HTTP={http_calls}, API Cost=0, video_render=false",
        f"- checks: {audit['n_pass']} pass / {audit['n_fail']} fail",
        "",
        "## B frozen regression",
        f"- R2bc local set_piece: {local_ids}",
        f"- long id: `set_piece_breakthrough:long:1`",
        f"- discovery == frozen: {canon(discovery) == canon(frozen_disc)}",
        f"- EDL == frozen preview: {canon(new_edl) == canon(frozen_edl)} "
        f"(segments={n_seg}, duration={dur}, semantic_anchors={n_sem})",
        f"- adapter roles match: {new_roles == frozen_roles}",
        f"- P1 intervals match: {new_intervals == frozen_intervals}",
        f"- local R2bc/disk unmodified: true required",
        f"- non-set_piece in recovery pack unchanged: {list(other_before)}",
        "",
        "## A/B/C compatibility",
    ]
    for label, doc in compat.items():
        lines.append(
            f"- **{label}**: set_piece_before={doc.get('set_piece_fingerprints_before')} "
            f"discovery_n={doc.get('discovery_n')} mode={doc.get('mode') or doc.get('skipped_reason') or 'integrated'}"
        )
    lines.extend(["", "## Failed checks"])
    if errors:
        for e in errors:
            lines.append(f"- `{e['check']}`: {e['detail']}")
    else:
        lines.append("- none")
    (OUT / "REGRESSION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({
        "n_pass": audit["n_pass"],
        "n_fail": audit["n_fail"],
        "http_calls": http_calls,
        "errors": [e["check"] for e in errors],
        "wall_sec": wall,
    }, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        err_path = OUT / "VALIDATION_EXCEPTION.txt"
        err_path.write_text(traceback.format_exc(), encoding="utf-8")
        print(traceback.format_exc())
        raise
