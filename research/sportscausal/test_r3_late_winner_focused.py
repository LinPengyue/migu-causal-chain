"""Focused Late Winner: business theme and scope invariants, no reference inputs."""
from copy import deepcopy
import pytest
from test_r3_late_winner_preview import inputs
from test_r3_big_win_preview import adapter, ids
from test_v3r_general import atom
from r3_late_winner_preview import build, FOCUSED_POLICY

def focused(steps=("0:1","1:1","2:1"),decisive=3,modify=None):
    def setup(e,s):
        t=e["atoms"]["g"+str(decisive)]["t"]-35
        winner=1 if int(steps[-1].split(":")[0])>int(steps[-1].split(":")[1]) else 2
        e["atoms"]["focus_attack"]=atom("focus_attack",t,f"{winner}队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]})
        if modify:
            modify(e,s)
    r,e,g,b,s=inputs(steps,decisive,modify=setup)
    original=deepcopy((r,e,g,b,s))
    report,out=build(r,e,g,b,s,focused=True)
    assert (r,e,g,b,s)==original
    assert report["status"]=="ANCHOR_PREVIEW_READY",report
    a=adapter(e,out)
    assert a["plan"]["a_story_template_context"]["decisive_goal_event_id"]=="g"+str(decisive)
    assert out["story_graph"]["composition_policy"]==FOCUSED_POLICY
    assert ids(out).count("g"+str(decisive))==1 and ids(out).count("full")==1
    assert not a["release_authorized"]
    return report,out,a

@pytest.mark.parametrize("steps,decisive,selected",[
    (("1:0",),1,["g1"]),
    (("0:1","1:1","2:1"),3,["g2","g3"]),
    (("1:0","1:1","1:2","2:2","3:2"),5,["g4","g5"]),
    (("0:1","1:1","2:1","3:1"),3,["g2","g3","g4"]),
    (("0:1","1:1","2:1","2:2","2:3","3:3","3:4"),7,["g6","g7"]),
])
def test_scope_not_full_score_montage(steps,decisive,selected):
    r,out,a=focused(steps,decisive)
    assert r["selected_score_goal_ids"]==selected
    assert [x["event_id"] for x in a["plan"]["a_story_template_context"]["goal_targets"]]==selected
    assert all(x not in ids(out) for x in r["omitted_score_goal_ids"])
    assert r["stage_counts"]["earlier_development"]==0
    assert len(r["full_score_path_goal_ids"])==len(steps)
    assert len(out["story_graph"]["source_candidate"]["full_score_path_provenance"])==len(steps)+1

def test_background_fallback_and_no_fabrication():
    def sparse(e,s):
        del e["atoms"]["focus_attack"]
    r,out,a=focused(modify=sparse)
    assert r["stage_counts"]["earlier_development"]==1
    assert r["stage_counts"]["decisive_leadup"]==0
    assert "g1" not in ids(out)

def test_no_post_goal_context():
    def no_post(e,s):
        del e["atoms"]["response"];del e["atoms"]["opponent"]
    r,out,a=focused(modify=no_post)
    assert r["stage_counts"]["after_decisive"]==0

def test_density_does_not_force_early_material():
    def dense(e,s):
        for k in range(12):
            eid="early_"+str(k)
            e["atoms"][eid]=atom(eid,10+5*k,"1队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]})
    low,_,_=focused()
    high,_,_=focused(modify=dense)
    assert low["selected_score_goal_ids"]==high["selected_score_goal_ids"]
    assert low["n_segments"]==high["n_segments"]
    assert high["stage_counts"]["earlier_development"]==0
