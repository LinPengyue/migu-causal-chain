"""K2/K3 synthetic source-bound preview and legacy adapter checks."""
from copy import deepcopy
import pytest
from test_draw_preservation_discovery import fixture
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_r3_big_win_preview import adapter,ids
from draw_preservation_discovery import discover
from r3_draw_preservation_preview import build

def inputs(reverse=False,dev=False):
    e,s=fixture(reverse)
    if dev:e["atoms"]["full"]["type"]="Kick_off"
    g=graph(e,s);b=project_roles(g)
    d=discover(e,g,b,s,allow_dev=dev,allow_dev_terminal_note=dev)
    return d,e,g,b,s

@pytest.mark.parametrize("reverse",[False,True])
def test_draw_preview_real_roles_and_context(reverse):
    args=inputs(reverse);before=deepcopy(args)
    r,out=build(*args)
    assert args==before and r["status"]=="ANCHOR_PREVIEW_READY"
    e=args[1];a=adapter(e,out);ctx=a["plan"]["a_story_template_context"]
    assert r["subjects"]==["team_2" if reverse else "team_1"]
    assert ids(out)[0]=="start" and ids(out)[-1]=="full"
    assert {"s1","r1","r2","s2","own"}<=set(ids(out))
    assert len(ids(out))==len(set(ids(out)))
    assert ctx["goal_targets"]==[] and ctx["terminal_evidence"]["terminal_score"]=="0:0"
    assert not any(x["role"].endswith("_goal_action") for x in a["edl"])
    assert a["edl"][-1]["role"]=="draw_full_time"
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])
    assert not out["story_graph"]["first_live_verified"] and not a["release_authorized"]

def test_development_terminal_is_not_native_full_time():
    args=inputs(dev=True)
    with pytest.raises(ValueError,match="development opt-in"):build(*args)
    r,out=build(*args,allow_dev=True)
    a=adapter(args[1],out);ctx=a["plan"]["a_story_template_context"]
    assert r["status"]=="ANCHOR_PREVIEW_READY_DEV"
    assert ctx["development_terminal_note"] and ctx["terminal_evidence"]["terminal_original_type"]=="Kick_off"
    assert a["edl"][-1]["role"]=="draw_terminal_note_conflict"
    assert args[1]["atoms"]["full"]["type"]=="Kick_off"

def test_frozen_discovery_tamper():
    args=inputs();args[0]["candidate"]["defending_team"]="team_2"
    with pytest.raises(ValueError,match="frozen draw"):build(*args)

def test_replay_not_materialized():
    from test_v3r_general import atom
    d,e,g,b,s=inputs()
    e["atoms"]["replay"]=atom("replay",65,"1队守门员扑救成功","Save",phase="REPLAY")
    g=graph(e,s);b=project_roles(g);d=discover(e,g,b,s)
    r,out=build(d,e,g,b,s)
    assert "replay" not in ids(out)
    assert all("replay" not in x["event_ids"] for x in out["context_pool"])
