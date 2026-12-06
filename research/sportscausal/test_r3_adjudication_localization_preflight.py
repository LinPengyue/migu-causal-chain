"""N2 preflight must not convert search windows into runnable clips."""
from copy import deepcopy
import pytest
from test_v3r_general import atom
from test_sustained_threat_discovery import fixture
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_adjudication_turning_point_discovery import cancelled
from adjudication_turning_point_discovery import discover
from r3_adjudication_localization_preflight import build

def inputs():
    e,s=fixture(atom("opening",100,"1队8号进球","Goal"),
                *cancelled(),
                atom("half",300,"下半场比赛开始","Kick_off"),
                atom("goal",400,"2队9号进球","Goal"))
    for t,value,side in ((110,"1:0","left"),(410,"1:1","right")):
        s["score_path"].append({"t_sec":t,"score":value,"delta_side":side,
                                "opening":False,"carrier_event_id":None})
    g=graph(e,s);b=project_roles(g);d=discover(e,g,b,s)
    assert len(d["candidates"])==1
    return d,e,g,b,s

def test_blocking_localization_graph():
    a=inputs();before=deepcopy(a)
    out=build(*a,a[0]["candidates"][0]["candidate_id"],"a"*64)
    assert a==before and out["status"]=="LOCALIZATION_REQUIRED"
    assert not out["render_authorized"] and not out["adapter_authorized"]
    assert "initial_edl" not in out and "materials" not in out
    g=out["story_graph"];n=next(x for x in g["nodes"] if x["kind"]=="adjudication_setback")
    assert n["node_type"]=="missing" and n["required"]
    assert n["event_ids"]==n["media_windows"]==[]
    assert n["semantic_witness_event_ids"]==["decision","shot","cancel"]
    assert not n["score_increment"]
    assert [x["goal_event_id"] for x in g["nodes"] if "goal_event_id" in x]==["opening","goal"]
    assert out["localization_request"]["source_search_window"]==[198,210]
    assert not out["localization_request"]["localized_media_windows"]
    assert any("half" in x["event_ids"] for x in g["context_candidates"])
    assert all(not set(x["event_ids"])&{"decision","shot","cancel"} for x in g["context_candidates"])

def test_tampered_frozen_result_rejected():
    a=inputs();a[0]["candidates"][0]["decision_setback"]["media_window"]=[201,203]
    with pytest.raises(ValueError,match="frozen adjudication discovery mismatch"):
        build(*a,a[0]["candidates"][0]["candidate_id"],"a"*64)

def test_source_hash_required():
    a=inputs()
    with pytest.raises(ValueError,match="source video SHA256 required"):
        build(*a,a[0]["candidates"][0]["candidate_id"],"")
