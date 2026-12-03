"""L2/L3 invariants using synthetic source evidence, not benchmark references."""
from copy import deepcopy
import pytest
from test_sustained_threat_discovery import fixture,shot
from test_v3r_general import atom
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_r3_big_win_preview import adapter,ids
from sustained_threat_discovery import discover
from r3_sustained_threat_preview import build

def inputs(side=1,goal=False,missing=False):
    e,s=fixture(shot("a",10,side,"Shot_Wide"),shot("b",20,side,"Shot_Wide"),
                shot("c",30,side),shot("d",90,side))
    e["atoms"]["response"]=atom("response",30,f"{3-side}队守门员扑救成功","Save",window=[29,31])
    if goal or missing:
        if goal:
            e["atoms"]["g"]=atom("g",50,"","Goal")
        e["atoms"]["carrier"]=atom("carrier",60,"球员控球","Pass")
        s["score_path"].append({"t_sec":60,"score":"1:0" if side==1 else "0:1",
            "opening":False,"delta_side":"left" if side==1 else "right",
            "carrier_event_id":"carrier","previous_score_observed_t_sec":30})
    g=graph(e,s);b=project_roles(g);r=discover(e,g,b,s)
    return r,e,g,b,s

def execute(args):
    before=deepcopy(args)
    r,out=build(*args,args[0]["candidates"][0]["candidate_id"])
    assert before==args and r["status"]=="ANCHOR_PREVIEW_READY"
    return r,out,adapter(args[1],out)

@pytest.mark.parametrize("side",[1,2])
def test_roles_and_physical_anchors(side):
    r,out,a=execute(inputs(side))
    assert set(ids(out))=={"a","b","c","d","response"}
    assert r["subjects"]==[f"team_{side}"] and r["n_segments"]==4
    ctx=a["plan"]["a_story_template_context"]
    assert ctx["goal_targets"]==ctx["goal_actions"]==[]
    assert not a["release_authorized"] and not out["story_graph"]["first_live_verified"]
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])

def test_localized_score_outcome_not_attack_actor():
    r,out,a=execute(inputs(goal=True))
    assert r["selected_score_goal_ids"]==["g"]
    n=next(n for n in out["story_graph"]["nodes"] if n.get("kind")=="sustained_score_outcome")
    assert n["actor"] is None and n["goal_executor"] is None and not n["attacking_actor_inferred"]
    row=next(x for x in a["edl"] if x.get("goal_event_id")=="g")
    assert row["tactical_role"]=="scoring_outcome" and row["role"].endswith("_goal_action")
    ctx=a["plan"]["a_story_template_context"]
    assert len(ctx["goal_actions"])==1 and not ctx["goal_targets"]

def test_unlocalized_score_is_not_clip():
    r,out,a=execute(inputs(missing=True))
    assert r["unlocalized_score_context"] and not r["selected_score_goal_ids"]
    assert "carrier" not in ids(out)
    assert a["plan"]["a_story_template_context"]["unlocalized_score_context"][0]["score_after"]=="1:0"
    assert not a["plan"]["a_story_template_context"]["goal_actions"]

def test_tamper_frozen_discovery():
    args=inputs();args[0]["candidates"][0]["subjects"]=["team_2"]
    with pytest.raises(ValueError,match="frozen sustained"):
        build(*args,"sustained_threat:1")
