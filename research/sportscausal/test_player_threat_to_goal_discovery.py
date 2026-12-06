"""M1 identity, independence and score-binding invariants."""
from copy import deepcopy
import pytest
from test_v3r_general import atom
from test_sustained_threat_discovery import fixture
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from player_threat_to_goal_discovery import discover

def shot(eid,t,team=1,num=9,result="Shot_On_Target",window=None,phase="LIVE"):
    return atom(eid,t,f"{team}队{num}号射门","Shot",{"Shot_Result":[result]},window=window,phase=phase)

def goal(eid,t,team=1,num=9,attrs=None,notes=None):
    return atom(eid,t,notes if notes is not None else f"{team}队{num}号进球","Goal",attrs)

def execute(atoms,steps=((310,"1:0","left"),),tier=None,allow_dev=False):
    e,s=fixture(*atoms)
    if tier:e["input_tier"]=tier
    for t,value,side in steps:
        s["score_path"].append({"t_sec":t,"score":value,"delta_side":side,"opening":False,
                                "carrier_event_id":None})
    g=graph(e,s);b=project_roles(g)
    before=deepcopy((e,g,b,s))
    out=discover(e,g,b,s,allow_dev=allow_dev)
    assert (e,g,b,s)==before
    assert not out["reference_used"] and not out["release_authorized"] and out["http_calls"]==0
    return out

@pytest.mark.parametrize("side",[1,2])
def test_repeated_goals_same_player_across_halftime(side):
    steps=((310,"1:0" if side==1 else "0:1","left" if side==1 else "right"),
           (610,"2:0" if side==1 else "0:2","left" if side==1 else "right"))
    d=execute([shot("a",100,side),goal("g1",300,side),
               atom("half",400,"上半场比赛结束","Full_time"),
               shot("b",450,side,result="Shot_Wide"),
               goal("g2",600,side)],steps)
    assert len(d["candidates"])==1
    c=d["candidates"][0]
    assert c["player"]=={"team":f"team_{side}","number":"9"}
    assert [g["event_id"] for g in c["scoring_goals"]]==["g1","g2"]
    assert [a["shot_event_ids"] for a in c["player_attack_beats"]]==[["a"],["b"]]
    assert c["player_attack_beats"][1]["grade"]=="attempt_only"
    assert "half" in c["unselected_context_event_ids"] and not c["causal_verified"]

@pytest.mark.parametrize("a",[
    shot("a",100,1,8),
    shot("a",100,2,9),
    shot("a",100,result="Shot_Wide"),
    shot("a",100,phase="REPLAY"),
    atom("a",100,"1队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]}),
    atom("a",100,"1队9号传球","Pass",{"BallController_player":["team_1_player_9"]}),
])
def test_no_unsupported_player_seed(a):
    assert not execute([a,goal("g",300)])["candidates"]

def test_same_goal_window_not_independent():
    assert not execute([shot("a",299,window=[298,302]),
                        atom("g",300,"1队9号进球","Goal",window=[298,302])])["candidates"]

def test_woodwork_independent_threat():
    assert execute([shot("a",100,result="Hit_Frame"),goal("g",300)])["candidates"]

def test_goal_player_conflict_rejected():
    d=execute([shot("a",100),goal("g",300,attrs={"BallController_player":["team_1_player_19"]})])
    assert not d["candidates"]
    assert any(x.get("reason")=="missing_or_conflicting_player_execution" for x in d["rejections"])

def test_goal_without_explicit_number_not_inferred_from_score_or_controller():
    d=execute([shot("a",100),goal("g",300,attrs={"BallController_player":["team_1_player_9"]},
                                 notes="1队球员进球")])
    assert not d["candidates"]

def test_unbound_and_cancelled_goals_rejected():
    assert not execute([shot("a",100),goal("g",300)],steps=())["candidates"]
    assert not execute([shot("a",100),goal("g",300,notes="1队9号进球但犯规了")])["candidates"]

def test_prior_goal_is_not_prior_threat():
    assert not execute([goal("g1",100),goal("g2",500)],
                       ((110,"1:0","left"),(510,"2:0","left")))["candidates"]

def test_terminal_rejects_post_match_material():
    assert not execute([shot("a",100),atom("end",200,"全场比赛结束","Full_time"),goal("g",300)])["candidates"]

def test_dev_explicit_opt_in():
    atoms=[shot("a",100),goal("g",300)]
    with pytest.raises(ValueError,match="development input"):
        execute(atoms,tier="HUMAN_ATOM_ENRICHED_DEV")
    assert execute(atoms,tier="HUMAN_ATOM_ENRICHED_DEV",allow_dev=True)["status"]=="CANDIDATE_READY_DEV"
