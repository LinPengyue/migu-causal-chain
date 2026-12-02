"""Late-winner long preview and native adapter invariants."""
from copy import deepcopy
import pytest

from test_r3_big_win_preview import fixture, adapter, ids
from test_r2a4_roles import graph
from test_v3r_general import atom
from r2a4_patterns import project_roles
from late_winner_discovery import discover, CLOCK_SCHEMA
from r3_late_winner_preview import build

def inputs(steps=("0:1","1:1","2:1"), decisive=3, modify=None):
    e,s=fixture(steps)
    if modify:
        modify(e,s)
    g=graph(e,s); b=project_roles(g)
    goal=e["atoms"]["g"+str(decisive)]
    w={"schema":CLOCK_SCHEMA,"video_id":e["video_id"],"event_id":goal["event_id"],
       "score_before":("0:0" if decisive==1 else steps[decisive-2]),
       "score_after":steps[decisive-1],"action_t_sec":goal["t"],
       "basis":"source_clock_at_action","source_ref":"synthetic_frame",
       "elapsed_match_sec_interval":[4920,4980]}
    r=discover(e,g,b,s,w)
    return r,e,g,b,s

def run(*args,**kwargs):
    r,e,g,b,s=inputs(*args,**kwargs)
    frozen=deepcopy((r,e,g,b,s))
    report,out=build(r,e,g,b,s)
    assert (r,e,g,b,s)==frozen
    return report,out,e

def test_complete_late_story():
    r,out,e=run()
    assert r["status"]=="ANCHOR_PREVIEW_READY"
    assert r["stage_counts"]["earlier_development"]>=1
    assert r["stage_counts"]["after_decisive"]>=1
    assert out["initial_edl"][-1]["event_ids"]==["full"]
    a=adapter(e,out)
    ctx=a["plan"]["a_story_template_context"]
    assert ctx["decisive_goal_event_id"]=="g3"
    assert [x["event_id"] for x in ctx["goal_targets"]]==["g1","g2","g3"]
    assert [x["role"] for x in a["edl"] if x["role"].endswith("_goal_action")]==[
        "opponent_take_lead_1_goal_action","winner_equalize_2_goal_action",
        "decisive_late_winner_goal_action"]
    assert all(ids(out).count(i)==1 for i in ("g1","g2","g3","attack","response","opponent","full"))
    assert not a["release_authorized"]
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])

def test_insurance_goal_not_decisive():
    r,out,e=run(("0:1","1:1","2:1","3:1"),3)
    assert r["status"]=="ANCHOR_PREVIEW_READY"
    roles=[x["role"] for x in adapter(e,out)["edl"]]
    assert roles.count("decisive_late_winner_goal_action")==1
    assert "winner_extend_lead_4_goal_action" in roles

def test_right_side_winner():
    r,out,e=run(("1:0","1:1","1:2"),3)
    assert r["subjects"]==["team_2"]
    assert "decisive_late_winner_goal_action" in [x["role"] for x in adapter(e,out)["edl"]]

def test_cancelled_attempt_not_score_target():
    def modify(e,s):
        e["atoms"]["cancel"]=atom("cancel",210,"越位在先，进球取消","Goal")
    r,out,e=run(modify=modify)
    assert "cancel" in ids(out)
    assert "cancel" not in [x["event_id"] for x in adapter(e,out)["plan"]["a_story_template_context"]["goal_targets"]]

def test_no_post_action_not_fabricated():
    def modify(e,s):
        del e["atoms"]["response"];del e["atoms"]["opponent"]
    r,out,e=run(modify=modify)
    assert r["status"]=="ANCHOR_PREVIEW_READY"
    assert r["stage_counts"]["after_decisive"]==0

def test_no_pre_action_blocks():
    def modify(e,s):
        del e["atoms"]["attack"]
    r,out,e=run(modify=modify)
    assert r["reason"]=="insufficient_independent_pre_decisive_evidence"
    assert out is None

def test_tampered_discovery_rejected():
    r,e,g,b,s=inputs()
    r["decisive_path_index"]=2
    with pytest.raises(ValueError):
        build(r,e,g,b,s)

def test_field_defense_and_leadup():
    def modify(e,s):
        e["atoms"]["defense"]=atom("defense",450,"1队球员截获2队球权","Defensive_action",
            {"Attacker":["2队球员"],"Defender":["1队球员"],"Defensive_Action":["Interception"]})
        e["atoms"]["defense"]["label"]="Interception"
    r,out,e=run(modify=modify)
    assert "defense" in ids(out)
    assert r["stage_counts"]["decisive_leadup"]>=1

def test_one_goal_match():
    def modify(e,s):
        # Place the shot before the sole goal and post-goal episodes.
        e["atoms"]["attack"]=atom("attack",70,"1队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]})
    r,out,e=run(("1:0",),1,modify=modify)
    assert r["status"]=="ANCHOR_PREVIEW_READY"
    assert "decisive_late_winner_goal_action" in [x["role"] for x in adapter(e,out)["edl"]]
