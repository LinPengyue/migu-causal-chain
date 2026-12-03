"""J3/J4 tests use synthetic independent atoms, never match IDs/reference EDLs."""
from copy import deepcopy
import pytest
from test_penalty_shootout_normalization import fixture as kick_fixture
from test_v3r_general import atom
from test_r2bc_patterns import score
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_r3_big_win_preview import adapter,ids
from penalty_shootout_normalization import discover_terminal_sequence
from r3_penalty_shootout_preview import build

def inputs(outcomes=("saved","scored","saved","scored","scored","saved","saved","scored"),
           first=1,scoreless=False,modify=None):
    e,_=kick_fixture(outcomes,first)
    for a in e["atoms"].values():
        a["t"]+=1000;a["window"]=[x+1000 for x in a["window"]]
    e["atoms"]["ft"].update(t=700,window=[699,701])
    e["atoms"]["et"].update(t=750,window=[749,751])
    e["atoms"]["pre"].update(t=950,window=[949,951])
    e["duration_sec"]+=1000
    if scoreless:
        e["atoms"]["pre"]["scores"]={"score_recognition":"0:0"}
        s=score()
    else:
        e["atoms"]["match1"]=atom("match1",100,"1队球员射门进球","Goal")
        e["atoms"]["match2"]=atom("match2",400,"2队球员射门进球","Goal")
        s=score((110,"1:0"),(410,"1:1"))
    e["atoms"]["threat"]=atom("threat",800,"1队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]})
    if modify:modify(e,s)
    r=discover_terminal_sequence(e,s,allow_dev=True)
    g=graph(e,s);bundle=project_roles(g)
    return r,e,g,bundle,s

def run(**kw):
    args=inputs(**kw);before=deepcopy(args)
    report,pack=build(*args,allow_dev=True)
    assert args==before
    assert report["status"]=="ANCHOR_PREVIEW_READY_DEV",report
    return report,pack,args[1]

@pytest.mark.parametrize("first",[1,2])
def test_two_score_domains_and_full_ledger(first):
    r,out,e=run(first=first)
    a=adapter(e,out);ctx=a["plan"]["a_story_template_context"]
    assert r["winner"]==f"team_{3-first}"
    assert r["match_score"]=="1:1"
    assert [x["event_id"] for x in ctx["goal_targets"]]==["match1","match2"]
    assert [x["goal_event_id"] for x in a["edl"] if x.get("goal_event_id")]==["match1","match2"]
    kicks=[x for x in a["edl"] if x.get("score_domain")=="shootout"]
    assert [x["shootout_attempt_index"] for x in kicks]==list(range(1,9))
    assert all(x["story_anchor"] and not x.get("goal_event_id") for x in kicks)
    assert len(ctx["attempt_targets"])==8 and kicks[-1]["shootout_decisive"]
    assert a["edl"][-1]["segment_id"]==kicks[-1]["segment_id"]
    assert a["plan"]["protagonist"]["side"] is None
    assert ids(out).count("ft")==ids(out).count("et")==1
    assert len(ids(out))==len(set(ids(out)))
    assert not r["phase_boundary_verified"] and not a["release_authorized"]
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])

def test_scoreless_uses_real_extra_time_development():
    r,out,e=run(scoreless=True)
    assert r["match_score"]=="0:0" and r["selected_match_goal_ids"]==[]
    assert "threat" in ids(out)
    assert not adapter(e,out)["plan"]["a_story_template_context"]["goal_targets"]

def test_decisive_miss_or_save_is_not_goal():
    r,out,e=run(outcomes=("scored","saved","scored","saved","scored","saved"))
    a=adapter(e,out)
    assert r["decisive_attempt_index"]==6
    assert a["edl"][-1]["shootout_outcome"]=="saved"
    assert a["edl"][-1]["shootout_decisive"] and not a["edl"][-1].get("goal_event_id")

def test_sudden_death_not_fixed_eight():
    r,out,e=run(outcomes=("scored",)*11+("saved",))
    assert r["decisive_attempt_index"]==12
    assert len(adapter(e,out)["plan"]["a_story_template_context"]["attempt_targets"])==12

def test_absent_save_stays_absent():
    r,out,e=run(modify=lambda e,s:e["atoms"].pop("k5"))
    assert "k5" not in ids(out)
    n=next(n for n in out["story_graph"]["nodes"] if n.get("attempt",{}).get("attempt_index")==6)
    assert n["attempt"]["save_annotation_missing"] and n["attempt"]["save_event_id"] is None

def test_frozen_discovery_tamper():
    r,e,g,b,s=inputs();r["state"]["winner"]="team_1"
    with pytest.raises(ValueError,match="frozen shootout"):build(r,e,g,b,s,allow_dev=True)

def test_no_dev_opt_in():
    r,e,g,b,s=inputs()
    with pytest.raises(ValueError,match="development-only"):build(r,e,g,b,s)

def test_unlocalized_match_goal_blocks():
    args=inputs(modify=lambda e,s:e["atoms"].pop("match2"))
    report,pack=build(*args,allow_dev=True)
    assert pack is None and report["reason"]=="unlocalized_match_score_transition"
