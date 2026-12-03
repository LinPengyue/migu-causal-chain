"""Coverage bridge contract tests; native binder replay is a separate gate."""
from copy import deepcopy
import pytest
from r3_critic_adapter import planner_proposal_view, source_partition, check_fresh_selection, binding_signature, coverage_search_enabled

def plan():
    return {"a_story_template_context":{"template_id":"late_winner","scope_start_path_index":2}}

def rows():
    return [{"segment_id":s,"media_in":a,"media_out":b,"story_anchor":anchor,
             "story_node_ids":["goal" if not anchor else s]}
            for s,a,b,anchor in [("a",0,5,True),("b",10,12,False),("c",15,17,False),("d",25,30,True)]]

def prop(pid,events):
    return {"proposal_id":pid,"scope":{"source_interval_sec":[5,25]},
            "events":[{"event_id":e,"source_pts_sec":t,"known_replay_or_slowmo":r}
                      for e,t,r in events],"relations":[],"summary":"unverified hypothesis"}

def binder(sel,pool,edl,tried):
    e=next(e for e in pool[0]["events"] if e["event_id"]==sel["selections"][0]["event_ids"][0])
    if e["source_pts_sec"]==13:
        raise ValueError("no_chronological_insert_window_for_event:"+e["event_id"])
    return {"windows":[{"source_pts_start":e["source_pts_sec"]-1,
                        "source_pts_end":e["source_pts_sec"]+1,"event_ids":[e["event_id"]]}]}

def test_partition_keeps_semantic_context_and_physical_gaps():
    o,g=source_partition(rows(),{"source_interval_sec":[5,25]})
    assert [x["segment_id"] for x in o]==["b","c"]
    assert g==[[5,10],[12,15],[17,25]]

def test_pure_existing_not_offered_mixed_preserved():
    p=[prop("old",[("e",11,False)]),prop("mixed",[("e",11,False),("n",21,False),("r",22,True)])]
    d=rows(); before=deepcopy((p,d))
    v,a=planner_proposal_view(plan(),p,d,[],binder)
    assert (p,d)==before
    assert [x["proposal_id"] for x in v]==["mixed"]
    assert v[0]["events"]==p[1]["events"]
    m=v[0]["r3_source_coverage"]
    assert m["existing_context_events"]==[{"event_id":"e","segment_id":"b"}]
    assert [x["event_id"] for x in m["new_window_events"]]==["n"]
    assert m["unselectable_events"]==[{"event_id":"r","reason":"annotated_replay_or_slowmo"}]
    assert a["raw_count"]==2 and a["planner_count"]==1

def test_native_rejection_not_offered():
    v,a=planner_proposal_view(plan(),[prop("bad",[("e",13,False)])],rows(),[],binder)
    assert v==[] and a["records"][0]["status"]=="NO_BINDABLE_NEW_EVENT"

@pytest.mark.parametrize("template",["comeback","keeper_rescue","set_piece_breakthrough",
    "turnover_to_goal","alternating_threats","threat_phase_change","lead_preservation",
    "equalization","big_win","late_winner","score_seesaw","penalty_shootout","future_template"])
def test_shared_coverage_all_templates(template):
    p=[prop("old",[("e",11,False)]),prop("replay",[("r",20,True)]),
       prop("mixed",[("e",11,False),("n",21,False),("r",22,True)])]
    ctx={"a_story_template_context":{"template_id":template}}
    original=deepcopy((ctx,p))
    v,a=planner_proposal_view(ctx,p,rows(),[],binder)
    assert (ctx,p)==original
    assert coverage_search_enabled(ctx)
    assert [q["proposal_id"] for q in v]==["mixed"]
    assert v[0]["events"]==p[2]["events"]
    assert a["records"][1]["status"]=="NO_BINDABLE_NEW_EVENT"
    assert a["records"][1]["unselectable_events"]==[{"event_id":"r","reason":"annotated_replay_or_slowmo"}]
    assert a["planner_count"]==1

@pytest.mark.parametrize("ctx",[{},{"a_story_template_context":None},
    {"a_story_template_context":{}},{"a_story_template_context":{"template_id":""}}])
def test_non_r3_context_unchanged(ctx):
    p=[prop("old",[("e",11,False)])]
    v,a=planner_proposal_view(ctx,p,rows(),[],binder)
    assert v is p and a is None

def test_runner_default_paid_and_explicit_legacy_optout():
    from run_r3_original_agent import resolve_coverage_mode
    ctx={"a_story_template_context":{"template_id":"penalty_shootout"}}
    assert resolve_coverage_mode(ctx,None,True)
    assert not resolve_coverage_mode(ctx,None,False)
    assert not resolve_coverage_mode(ctx,False,True)
    assert resolve_coverage_mode(ctx,True,False)
    assert not resolve_coverage_mode({},None,True)

def test_no_identical_retry_without_new_evidence():
    s={"selections":[{"proposal_id":"x","event_ids":["a","b"],"relation_ids":["r"]}],"rationale":"first"}
    sig=binding_signature(rows(),[])
    f=[{"status":"PLAN_NOT_BOUND","selection":s,"r3_binding_signature":sig}]
    again=deepcopy(s);again["rationale"]="different words";again["selections"][0]["event_ids"].reverse()
    with pytest.raises(ValueError,match="r3_same_failed_binding"):
        check_fresh_selection(again,f,sig)
    check_fresh_selection(again,f,"new-evidence")
    again["selections"][0]["event_ids"]=["b","c"]
    check_fresh_selection(again,f,sig)
