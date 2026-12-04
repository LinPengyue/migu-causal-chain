"""L7.2 source-based multi-phase graph and native adapter invariants."""
from copy import deepcopy
import pytest
from test_sustained_threat_discovery import fixture,shot
from test_v3r_general import atom
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_r3_big_win_preview import adapter,ids
from sustained_threat_discovery import discover
from sustained_threat_phase_composition import compose
from r3_sustained_multiphase_preview import build,POLICY

def inputs(side=1,goal=False,missing=False):
    e,s=fixture(shot("a",10,side),shot("b",20,side,"Shot_Wide"),
                shot("c",30,3-side,result="Hit_Frame"),
                atom("half",40,"上半场比赛结束","Full_time"),
                shot("d",50,side),shot("f",90,side))
    if goal or missing:
        if goal:
            e["atoms"]["g"]=atom("g",60,"","Goal")
        e["atoms"]["carrier"]=atom("carrier",70,"球员控球","Pass")
        s["score_path"].append({"t_sec":70,"score":"1:0" if side==1 else "0:1",
            "opening":False,"delta_side":"left" if side==1 else "right",
            "carrier_event_id":"carrier","previous_score_observed_t_sec":50})
    g=graph(e,s);b=project_roles(g);d=discover(e,g,b,s);c=compose(d,s)
    assert c["status"]=="COMPOSITION_CANDIDATE_READY"
    return d,c,e,g,b,s

def execute(args):
    before=deepcopy(args)
    r,out=build(*args,args[1]["candidates"][0]["candidate_id"])
    assert args==before
    return r,out,adapter(args[2],out)

@pytest.mark.parametrize("side",[1,2])
def test_phase_roles_and_boundary(side):
    r,out,a=execute(inputs(side))
    assert set(ids(out))=={"a","b","c","half","d","f"}
    assert r["phase_count"]==2 and r["subjects"]==[f"team_{side}"]
    g=out["story_graph"];assert g["composition_policy"]==POLICY
    assert not g["first_live_verified"] and not g["release_authorized"]
    anchors=[n for n in g["nodes"] if n["required"]]
    assert [n["kind"] for n in anchors]==["sustained_attack_episode"]*2+[
        "sustained_opponent_interruption","sustained_phase_boundary"]+["sustained_attack_episode"]*2
    assert anchors[2]["actor"]==f"team_{3-side}" and anchors[3]["actor"] is None
    assert all(not x["causal_verified"] for x in g["edges"])
    ctx=a["plan"]["a_story_template_context"]
    assert ctx["phase_boundary_event_ids"]==["half"]
    assert [p["independently_qualified"] for p in ctx["phase_structure"]]==[False,True]
    assert ctx["interruption_structure"][0]["subjects"]==[f"team_{3-side}"]
    assert not ctx["goal_actions"] and not ctx["goal_targets"]

def test_score_outcome_stays_actorless():
    r,out,a=execute(inputs(goal=True))
    assert r["selected_score_goal_ids"]==["g"]
    n=next(n for n in out["story_graph"]["nodes"] if n.get("kind")=="sustained_score_outcome")
    assert n["actor"] is None and n["phase_index"]==2 and not n["attacking_actor_inferred"]
    ctx=a["plan"]["a_story_template_context"]
    assert len(ctx["goal_actions"])==1 and not ctx["goal_targets"]

def test_missing_score_remains_observation_only():
    r,out,a=execute(inputs(missing=True))
    assert r["unlocalized_score_context"] and "carrier" not in ids(out)
    assert not a["plan"]["a_story_template_context"]["goal_actions"]

def test_tampered_composition_rejected():
    args=inputs()
    args[1]["candidates"][0]["phase_boundary_event_ids"]=[]
    with pytest.raises(ValueError,match="frozen multiphase composition mismatch"):
        build(*args,"sustained_multiphase:1")

def test_tampered_discovery_rejected():
    args=inputs()
    args[0]["phase_boundary_event_ids"]=[]
    with pytest.raises(ValueError,match="frozen sustained threat discovery mismatch"):
        build(*args,"sustained_multiphase:1")


def test_shared_goal_same_physical_material():
    args=inputs(goal=True)
    _,_,e,_,_,score=args
    # Untyped but independently score-bound goal shares exactly the shot window.
    e["atoms"]["g"]["window"]=deepcopy(e["atoms"]["d"]["window"])
    e["atoms"]["g"]["t"]=50.5
    # Co-window equality alone is NOT shared source membership. The R2a.4
    # score outcome requires an adjacent predicted Shot->Goal chain to
    # preserve the shot in its event_ids. Verify the unsupported case first.
    g=graph(e,score);b=project_roles(g);d=discover(e,g,b,score);c=compose(d,score)
    assert g["goal_bindings"]["bindings"][0]["event_id"]=="g"
    outcome=next(x for x in b["episodes"] if x["predicate"]=="scoring_outcome")
    assert outcome["event_ids"]==["g"]
    r,out,a=execute((d,c,e,g,b,score))
    assert r["selected_score_goal_ids"]==[]
    assert any(x["goal_event_id"]=="g" for x in r["unselected_localized_score_context"])
    assert not a["plan"]["a_story_template_context"]["goal_actions"]
    # Supply a synthetic predicted chain, not human gold or a reference.
    from test_causal_episodes import chain
    chain(e,["d","g"],subtype="team_buildup_goal")
    g=graph(e,score);b=project_roles(g);d=discover(e,g,b,score);c=compose(d,score)
    outcome=next(x for x in b["episodes"] if x["predicate"]=="scoring_outcome")
    assert outcome["event_ids"]==["d","g"]
    r,out,a=execute((d,c,e,g,b,score))
    assert r["selected_score_goal_ids"]==["g"]
    assert r["shared_score_outcome_anchors"][0]["goal_event_id"]=="g"
    nodes=[n for n in out["story_graph"]["nodes"] if n["required"]]
    outcome=next(n for n in nodes if n.get("kind")=="sustained_score_outcome")
    attack=next(n for n in nodes if n["node_id"]==outcome["shared_attack_anchor_id"])
    assert outcome["actor"] is None and attack["actor"]=="team_1"
    assert outcome["material_ids"]==attack["material_ids"]
    assert r["n_segments"]==6
    row=next(x for x in a["edl"] if x.get("goal_event_id")=="g")
    assert {"d","g"}<=set(row["event_ids"])
    assert row["tactical_role"]=="scoring_outcome"
    assert len(a["plan"]["a_story_template_context"]["goal_actions"])==1
    assert any(x.get("relation")=="co_window_attack_and_bound_score_outcome"
               and not x["causal_verified"] for x in out["story_graph"]["edges"])

@pytest.mark.parametrize("case",["partial_window","no_shared_event","other_actor","other_phase","already_goal","multiple_overlaps"])
def test_shared_outcome_fail_closed(case):
    from r3_sustained_multiphase_preview import _shared_outcome_anchor
    node={"node_id":"attack","kind":"sustained_attack_episode","phase_index":2,
          "actor":"team_1","phase_goal_event_ids":[],"event_ids":["shot"],"media_windows":[[10,20]]}
    nodes=[node];ws=[[10,20]];members=["shot","goal"]
    assert _shared_outcome_anchor(nodes,2,"team_1",members,ws)=="attack"
    if case=="partial_window":ws=[[11,20]]
    elif case=="no_shared_event":members=["goal"]
    elif case=="other_actor":node["actor"]="team_2"
    elif case=="other_phase":node["phase_index"]=1
    elif case=="already_goal":node["phase_goal_event_ids"]=["other_goal"]
    elif case=="multiple_overlaps":nodes.append({**node,"node_id":"other"})
    assert _shared_outcome_anchor(nodes,2,"team_1",members,ws) is None
