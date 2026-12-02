"""H3.5 diagnostic-only synthetic scale sweep for the frozen Late Winner.
No real-match transfer claim, model calls, media rendering or tuning.
Run directly to save per-scenario metrics; run pytest for invariants.
"""
import argparse
import json
from pathlib import Path
from collections import Counter

from test_r3_late_winner_preview import run
from test_r3_big_win_preview import adapter, ids
from test_v3r_general import atom

PATHS = (
    ("stalemate", ("1:0",), 1),
    ("comeback", ("0:1","1:1","2:1"), 3),
    ("seesaw", ("1:0","1:1","1:2","2:2","3:2"), 5),
    ("insurance", ("0:1","1:1","2:1","3:1"), 3),
    ("seesaw_right", ("0:1","1:1","2:1","2:2","2:3","3:3","3:4"), 7),
)

def scenario(name,steps,decisive,density):
    winner=1 if int(steps[-1].split(":")[0])>int(steps[-1].split(":")[1]) else 2
    other=3-winner
    def modify(e,s):
        # Keep exact same score actions and terminal evidence across densities.
        # All source annotations here are synthetic; not derived from FanEdit.
        for key in ("attack","response","opponent"):
            del e["atoms"][key]
        times=[0]+[e["atoms"]["g"+str(i)]["t"] for i in range(1,len(steps)+1)]+[e["atoms"]["full"]["t"]]
        for i,(lo,hi) in enumerate(zip(times,times[1:])):
            if i==len(steps) and density==0:
                continue
            n=max(1,density)
            for k in range(n):
                # Nonoverlapping evidence, deliberately same semantic function.
                t=lo+(hi-lo)*(k+1)/(n+1)
                for offset,tag,side,typ,attrs in (
                    (-3,"w",winner,"Shot",{"Shot_Result":["Shot_On_Target"]}),
                    (0,"o",other,"Shot",{"Shot_Result":["Shot_Off_Target"]}),
                    (3,"d",winner,"Defensive_action",{"Attacker":[f"{other}队球员"],"Defender":[f"{winner}队球员"],"Defensive_Action":["Interception"]})):
                    eid=f"synthetic_{i}_{k}_{tag}"
                    note=(f"{side}队球员截获{other}队球权" if tag=="d" else f"{side}队球员射门")
                    a=atom(eid,t+offset,note,typ,attrs)
                    if tag=="d":
                        a["label"]="Interception"
                    e["atoms"][eid]=a
    r,out,e=run(steps,decisive,modify=modify)
    assert r["status"]=="ANCHOR_PREVIEW_READY",r.get("reason")
    a=adapter(e,out)
    ctx=a["plan"]["a_story_template_context"]
    goal_ids=["g"+str(i) for i in range(1,len(steps)+1)]
    assert [x["event_id"] for x in ctx["goal_targets"]]==goal_ids
    assert ctx["decisive_goal_event_id"]=="g"+str(decisive)
    assert all(ids(out).count(x)==1 for x in goal_ids+["full"])
    assert [x["role"] for x in a["edl"]].count("decisive_late_winner_goal_action")==1
    assert out["initial_edl"][-1]["event_ids"]==["full"]
    assert all(x["media_out"]<=y["media_in"] for x,y in zip(out["initial_edl"],out["initial_edl"][1:]))
    assert not a["release_authorized"] and not a["first_live_verified"]
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])
    # Current algorithm promises at most one representative per function
    # within each score interval, not a fixed whole-story segment count.
    counts=Counter()
    for g in r["context_groups"]:
        for label in r["selected_groups"].get(g["group_id"],[]):
            counts[(tuple(g["score_interval"]),label)]+=1
    assert max(counts.values(),default=0)<=1
    if density==0:
        assert r["stage_counts"]["after_decisive"]==0 or decisive<len(steps)
    return {"scenario":name,"synthetic":True,"density":density,
            "goal_count":len(steps),"decisive_path_index":decisive,
            "atom_count":len(e["atoms"]),"context_candidates":len(r["context_groups"]),
            "selected_context_groups":len(r["selected_groups"]),
            "stage_counts":r["stage_counts"],"n_segments":r["n_segments"],
            "duration_sec":r["duration_sec"],"decisive_goal_count":1,
            "goal_coverage":1.0,"essential_context_chars":len(json.dumps({"a_story_template_context":ctx},ensure_ascii=False,sort_keys=True)),
            "first_live_verified":False,"release_authorized":False}

def sweep():
    rows=[]
    for name,steps,decisive in PATHS:
        for density in (1,8):
            rows.append(scenario(name,steps,decisive,density))
    rows.append(scenario("no_post_goal_context",("1:0",),1,0))
    return {"schema":"sportscausal_late_winner_scale_diagnostic_v1",
            "synthetic_only":True,"real_cross_match_ready":None,
            "http_calls":0,"rows":rows,
            "claim_boundary":"Structural and scale stress only; no semantic quality, real-match transfer or target length assertion."}

def test_late_winner_scale_sweep():
    report=sweep()
    assert len(report["rows"])==11
    assert len({r["n_segments"] for r in report["rows"]})>1

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    out=Path(a.out)
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf-8") as f:
        json.dump(sweep(),f,ensure_ascii=False,indent=2)
        f.write("\n")
