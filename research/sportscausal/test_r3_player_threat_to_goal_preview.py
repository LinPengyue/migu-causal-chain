"""M2/M3 source-bound focal story and adapter invariants."""
from copy import deepcopy
import pytest
from test_v3r_general import atom
from test_sustained_threat_discovery import fixture
from test_player_threat_to_goal_discovery import shot,goal
from test_causal_episodes import chain
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_r3_big_win_preview import adapter,ids
from player_threat_to_goal_discovery import discover
from r3_player_threat_to_goal_preview import build,POLICY

def inputs(side=1):
    s1="1:0" if side==1 else "0:1"
    s2="2:0" if side==1 else "0:2"
    s3="3:0" if side==1 else "0:3"
    e,s=fixture(shot("a",100,side),
        shot("s",299.5,side,window=[299,301]),
        goal("g1",300,side),
        goal("other",500,side,num=8),
        shot("b",600,side,result="Shot_Wide"),
        goal("g2",800,side))
    chain(e,["s","g1"],subtype="team_buildup_goal")
    for t,value in [(310,s1),(510,s2),(810,s3)]:
        s["score_path"].append({"t_sec":t,"score":value,"delta_side":"left" if side==1 else "right",
                                 "opening":False,"carrier_event_id":None})
    g=graph(e,s);b=project_roles(g);d=discover(e,g,b,s)
    assert len(d["candidates"])==1
    return d,e,g,b,s

@pytest.mark.parametrize("side",[1,2])
def test_focal_goals_and_optional_score_context(side):
    args=inputs(side);before=deepcopy(args)
    d,e,g,b,s=args
    out=build(*args,d["candidates"][0]["candidate_id"])
    assert args==before
    assert out["story_graph"]["composition_policy"]==POLICY
    assert out["story_graph"]["category"]=="人物故事链"
    assert set(ids(out))=={"a","s","g1","b","g2"}
    assert len(out["initial_edl"])==4
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])
    assert not out["story_graph"]["first_live_verified"]
    r=out["selection_report"]
    assert r["selected_shot_ids"]==["a","b"] and r["selected_goal_ids"]==["g1","g2"]
    assert [x["event_id"] for x in r["other_score_context"]]==["other"]
    assert any("other" in c["event_ids"] for c in out["context_pool"])
    a=adapter(e,out)
    ctx=a["plan"]["a_story_template_context"]
    assert ctx["focal_player"]=={"team":f"team_{side}","number":"9"}
    assert [x["event_id"] for x in ctx["goal_targets"]]==["g1","g2"]
    assert [x["event_id"] for x in ctx["goal_actions"]]==["g1","g2"]
    assert a["plan"]["protagonist"]["player_number"]=="9"
    assert len([x for x in a["edl"] if x.get("goal_event_id")])==2
    assert all(x["tactical_role"]=="scoring_outcome" for x in a["edl"] if x.get("goal_event_id"))

def test_tampered_candidate_rejected():
    args=inputs()
    args[0]["candidates"][0]["player"]["number"]="10"
    with pytest.raises(ValueError,match="frozen player discovery mismatch"):
        build(*args,args[0]["candidates"][0]["candidate_id"])

def test_tampered_goal_identity_rejected_in_adapter():
    args=inputs();d,e,g,b,s=args
    out=build(*args,d["candidates"][0]["candidate_id"])
    n=next(x for x in out["story_graph"]["nodes"] if x["kind"]=="player_goal")
    n["focal_player"]["number"]="10"
    with pytest.raises(ValueError,match="invalid focal player goal"):
        adapter(e,out)
