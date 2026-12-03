"""Synthetic tests: independent threat runs, interruptions and provenance."""
from copy import deepcopy
import pytest
from test_v3r_general import atom,evidence
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from sustained_threat_discovery import discover

def shot(i,t,side=1,result="Shot_On_Target",window=None):
    return atom(i,t,f"{side}队球员射门","Shot",{"Shot_Result":[result]},window=window)
def fixture(*atoms):
    e=evidence(*atoms);e["duration_sec"]=1000
    s={"video_id":"v","score_side_mapping":{"left":"team_1","right":"team_2"},
       "score_path":[{"opening":True,"score":"0:0","t_sec":0,"carrier_event_id":None,"delta_side":None}]}
    return e,s
def run(*atoms,allow_dev=False,tier=None):
    e,s=fixture(*atoms)
    if tier:e["input_tier"]=tier
    g=graph(e,s);b=project_roles(g);before=deepcopy((e,s,g,b))
    d=discover(e,g,b,s,allow_dev=allow_dev)
    assert before==(e,s,g,b) and not d["release_authorized"]
    return d

@pytest.mark.parametrize("side",[1,2])
def test_same_team_independent_threats(side):
    d=run(shot("a",10,side),shot("b",20,side,"Shot_Wide"),shot("c",30,side))
    assert d["status"]=="CANDIDATE_READY"
    c=d["candidates"][0]
    assert c["subjects"]==[f"team_{side}"] and c["n_independent_beats"]==3
    assert c["n_strict_threat_beats"]==2

def test_attempt_count_not_danger():
    assert not run(shot("a",10,result="Shot_Wide"),shot("b",20),shot("c",30,result="Shot_Wide"))["candidates"]

def test_opponent_attempt_breaks_run():
    assert not run(shot("a",10),shot("b",20,2,"Shot_Wide"),shot("c",30))["candidates"]

def test_half_time_breaks_run_even_if_same_team():
    assert not run(shot("a",10),atom("half",20,"上半场比赛结束","Full_time"),shot("b",30))["candidates"]

def test_shared_footage_not_two_threats():
    assert not run(shot("a",10,window=[9,13]),shot("b",11,window=[9,13]))["candidates"]

def test_woodwork_is_explicit_danger():
    d=run(shot("a",10,result="Hit_Frame"),shot("b",30))
    assert d["candidates"][0]["n_strict_threat_beats"]==2
    assert d["physical_beats"][0]["local_woodwork_witness_ids"]==["a"]

def test_dev_requires_opt_in():
    with pytest.raises(ValueError,match="development input"):
        run(shot("a",10),shot("b",20),tier="HUMAN_ATOM_ENRICHED_DEV")
    assert run(shot("a",10),shot("b",20),tier="HUMAN_ATOM_ENRICHED_DEV",allow_dev=True)["status"]=="CANDIDATE_READY_DEV"

def test_replay_is_not_an_independent_threat():
    b=shot("b",20);b["broadcast_phase"]="REPLAY"
    assert not run(shot("a",10),b)["candidates"]
