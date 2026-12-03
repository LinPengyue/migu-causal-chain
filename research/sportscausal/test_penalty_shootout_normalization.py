"""Independent synthetic native annotation fixtures; no match/reference IDs."""
from copy import deepcopy
import pytest
from test_v3r_general import atom,evidence
from penalty_shootout_normalization import discover_terminal_sequence

def fixture(outcomes=("saved","scored","saved","scored","scored","saved","saved","scored"),first=1):
    rows=[atom("ft",20,"裁判吹哨，全场比赛结束","Full_time"),
          atom("et",30,"1队球员发球，加时比赛开始","Kick_off"),
          atom("pre",40,"双方争顶","Win_an_aerial_duel")]
    rows[-1]["scores"]={"score_recognition":"1:1"}
    for i,o in enumerate(outcomes):
        s=first if i%2==0 else 3-first
        t=100+i*20;w=[t-2,t+8]
        claim=f"{s}队球员点球"+{"scored":"打进","saved":"被扑","missed":"打偏"}[o]
        rows.extend([atom(f"p{i}",t,claim,"Penalty_",{"Related_Player":[f"{s}队球员"]},window=w),
                     atom(f"s{i}",t+2,claim,"Shot",window=w)])
        if o!="missed":
            rows.append(atom(f"k{i}",t+3,f"{3-s}队守门员扑救"+("成功" if o=="saved" else "失误"),"Save",window=w))
        if o=="scored":rows.append(atom(f"g{i}",t+4,claim,"Goal",{"Related_Player":[f"{s}队球员"]},window=w))
    e=evidence(*rows);e["duration_sec"]=100+len(outcomes)*20+20
    e["input_tier"]="HUMAN_ATOM_ENRICHED_DEV"
    score={"video_id":"v","score_path":[{"score":"0:0","t_sec":0},{"score":"1:1","t_sec":15}]}
    return e,score

def run(e,s):return discover_terminal_sequence(e,s,allow_dev=True)

@pytest.mark.parametrize("first",[1,2])
def test_decided_without_fixed_side_or_absolute_clock(first):
    e,s=fixture(first=first);before=deepcopy((e,s))
    r=run(e,s);assert r["status"]=="CANDIDATE_READY_DEV",r
    assert (e,s)==before
    assert r["state"]["winner"]==f"team_{3-first}"
    assert r["state"]["decisive_attempt_index"]==8
    assert r["state"]["shootout_score"]=={f"team_{first}":1,f"team_{3-first}":3}
    assert not r["phase_boundary_verified"] and not r["attempt_ledger_verified"]
    assert r["phase_evidence"]["exact_phase_start_sec"] is None
    assert r["state"]["attempts"][0]["action_event_id"]=="s0"

def test_goal_note_conflict_narrowly_resolved_without_mutation():
    e,s=fixture();e["atoms"]["g4"]["notes"]="2队球员点球打进"
    before=deepcopy(e);r=run(e,s)
    assert r["status"]=="CANDIDATE_READY_DEV",r
    assert e==before and r["annotation_conflicts"][0]["event_id"]=="g4"
    assert r["state"]["attempts"][4]["side"]=="team_1"

def test_missing_save_atom_is_not_fabricated():
    e,s=fixture();del e["atoms"]["k5"]
    r=run(e,s);assert r["status"]=="CANDIDATE_READY_DEV",r
    assert r["missing_save_annotation_attempt_indices"]==[6]
    assert r["state"]["attempts"][5]["save_event_id"] is None

@pytest.mark.parametrize("case,reason",[
    ("no_et","missing_explicit_extra_time_start"),
    ("no_ft","missing_pre_extra_time_full_time"),
    ("not_tied","pre_shootout_score_not_tied_or_conflicting"),
    ("open_play","non_penalty_terminal_suffix"),
    ("different_score","mixed_score_domain_requires_normalization"),
    ("actor_conflict","penalty_shot_claim_missing_or_conflicting"),
    ("goal_attr_conflict","goal actor attribute conflict"),
    ("retake","retake unresolved"),
])
def test_ambiguity_blocks(case,reason):
    e,s=fixture()
    if case=="no_et":del e["atoms"]["et"]
    if case=="no_ft":del e["atoms"]["ft"]
    if case=="not_tied":e["atoms"]["pre"]["scores"]["score_recognition"]="1:0"
    if case=="open_play":e["atoms"]["pass"]=atom("pass",111,"1队传球","Pass")
    if case=="different_score":e["atoms"]["p0"]["scores"]={"score_recognition":"0:1"}
    if case=="actor_conflict":e["atoms"]["s0"]["notes"]="2队球员点球被扑"
    if case=="goal_attr_conflict":e["atoms"]["g4"]["attributes"]["Related_Player"]=["2队球员"]
    if case=="retake":e["atoms"]["p0"]["notes"]+="，重罚"
    r=run(e,s);assert r["status"]=="NOT_READY" and r["reason"]==reason,r

def test_incomplete_suffix_not_a_decision():
    e,s=fixture(("saved","scored"));assert run(e,s)["reason"]=="incomplete_penalty_sequence"

def test_nondev_phase_inference_disallowed():
    e,s=fixture()
    with pytest.raises(ValueError,match="development-only"):discover_terminal_sequence(e,s)
