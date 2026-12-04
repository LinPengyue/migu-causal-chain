"""Unit tests of the isolated L7 composition gate (not visual validation)."""
from copy import deepcopy
from sustained_threat_phase_composition import compose

def fixture():
    def beat(i,actor,grade):
        return {"beat_id":str(i),"actor":actor,"grade":grade,"span":[i*10,i*10+1],
                "media_windows":[[i*10,i*10+1]]}
    bs=[beat(1,"team_1","strict_threat"),beat(2,"team_1","attempt_only"),
        beat(3,"team_2","strict_threat"),beat(4,"team_1","strict_threat"),
        beat(5,"team_1","strict_threat")]
    def run(a,b,actor,reason=None):
        r={"beat_ids":[str(i) for i in range(a,b+1)],"subjects":[actor],
           "observed_interval":[a*10,b*10+1],"adverse_score_context_ids":[]}
        if reason:r["reason"]=reason
        return r
    d={"video_id":"v","input_tier":"RAW_EVENTS_ONLY","physical_beats":bs,
       "diagnostics":[run(1,2,"team_1","fewer_than_two_independent_strict_threats"),
                      run(3,3,"team_2","fewer_than_two_independent_strict_threats")],
       "candidates":[run(4,5,"team_1")],"phase_boundary_event_ids":["half"],
       "barriers":[{"from":"2","to":"3","phase_boundary_event_ids":[],"adverse_score_episode_ids":[]},
                   {"from":"3","to":"4","phase_boundary_event_ids":["half"],"adverse_score_episode_ids":[]}]}
    s={"video_id":"v","score_side_mapping":{"left":"team_1","right":"team_2"},
       "score_path":[{"t_sec":0,"score":"1:0"}]}
    return d,s

def test_composition_preserves_interruption_and_local_result():
    d,s=fixture(); old=deepcopy(d)
    c=compose(d,s)["candidates"][0]
    assert d==old and c["n_independent_beats"]==4 and c["n_strict_threat_beats"]==3
    assert c["interruption_runs"][0]["subjects"]==["team_2"]
    assert not c["continuous_possession"] and not c["causal_verified"]

def test_no_boundary_no_composition():
    d,s=fixture();d["barriers"][1]["phase_boundary_event_ids"]=[]
    assert not compose(d,s)["candidates"]

def test_no_strict_evidence_in_weak_run():
    d,s=fixture();d["physical_beats"][0]["grade"]="attempt_only"
    assert not compose(d,s)["candidates"]

def test_opponent_score_change_blocks():
    d,s=fixture();s["score_path"].append({"t_sec":35,"score":"1:1"})
    assert not compose(d,s)["candidates"]

def test_no_qualified_phase():
    d,s=fixture();r=d["candidates"].pop()
    r["reason"]="fewer_than_two_independent_strict_threats";d["diagnostics"].append(r)
    assert not compose(d,s)["candidates"]

def test_unaccounted_beat_blocks():
    d,s=fixture();d["physical_beats"].append({"beat_id":"other","span":[35,36]})
    assert not compose(d,s)["candidates"]
