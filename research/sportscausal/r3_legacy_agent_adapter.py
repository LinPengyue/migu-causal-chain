"""R4/R5.1 — adapt frozen R3 outputs to the ORIGINAL V3-A agent.

This module contains no alternate Planner, Verifier, P1/P2/P3 or loop.
The default command only prepares the native input and calls original P1
preparation with api=None. Rendering/agent execution is a separate opt-in.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from template_graph import check, read, write, number, event_window, known_nonlive

SCHEMA = "sportscausal_r3_legacy_adapter_v1"

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()

def overlap(a,b):
    return a[0]<b[1] and b[0]<a[1]

def validate_source_events(evidence,doc):
    events=doc if isinstance(doc,list) else doc.get("events")
    check(isinstance(events,list),"native event list required")
    index={}
    for e in events:
        eid=e.get("event_id")
        check(isinstance(eid,str) and eid and eid not in index,"duplicate/missing native event id")
        index[eid]=e
    for eid,a in evidence["atoms"].items():
        check(eid in index,"evidence atom absent from native events: "+eid)
        w=event_window(index[eid],evidence["duration_sec"])
        check(w is not None and w[0]==a["window"] and w[1]==a["t"],"native source PTS mismatch: "+eid)
        check(not known_nonlive(index[eid]),"evidence atom is annotated nonlive: "+eid)
    return events

def _role(n, template_id=None):
    if template_id=="red_card_restructuring" and n.get("node_type")=="anchor":
        kind=n.get("kind")
        if kind in {"pre_score","post_score"}:
            b=n["goal_roles"][0]["score_binding"]
            check(b["event_id"]==n.get("goal_event_id") and b["event_id"] in n["event_ids"]
                  and b["score_after"]==n["score"] and b["score_beneficiary"]==n["actor"],
                  "red-card score binding mismatch")
            return "red_card_"+kind+"_"+str(b["path_index"])+"_goal_action"
        if kind=="dismissal":return "red_card_dismissal"
        if kind in {"pre_attack","pre_keeper","post_attack","post_keeper"}:return "red_card_"+kind
    if template_id=="adjudication_turning_point" and n.get("node_type")=="anchor":
        if n.get("kind")=="adjudication_setback":
            check(n.get("score_increment") is False and n.get("cancelled_goal_context_ids"),"invalid adjudication setback")
            return "adjudication_cancelled_attempt"
        if n.get("kind") in {"prior_score_context","effective_score_outcome"}:
            b=n["goal_roles"][0]["score_binding"]
            check(b["event_id"]==n.get("goal_event_id") and b["event_id"] in n["event_ids"]
                  and b["score_after"]==n["score"] and b["score_beneficiary"]==n["actor"],"adjudication score binding mismatch")
            return ("adjudication_prior" if n["kind"]=="prior_score_context" else "adjudication_effective")+"_"+str(b["path_index"])+"_goal_action"
    if template_id=="player_threat_to_goal" and n.get("node_type")=="anchor":
        if n.get("kind")=="player_goal":
            b=n["goal_roles"][0]["score_binding"]
            check(b["event_id"]==n.get("goal_event_id") and b["event_id"] in n["event_ids"]
                  and b["score_after"]==n["score"] and b["score_beneficiary"]==n["actor"],
                  "player goal binding mismatch")
            return "player_"+b["event_id"]+"_goal_action"
        if n.get("kind")=="player_attack":
            return n["predicate"]
    if template_id=="penalty_shootout" and n.get("node_type")=="anchor":
        if n.get("kind")=="shootout_attempt":
            a=n["attempt"]
            check(a["action_event_id"] in n["event_ids"] and a["side"]==n["actor"]
                  and a["outcome"] in {"scored","saved","missed","forfeited"},"invalid shootout role")
            return ("decisive_" if a["decisive"] else "")+f"shootout_attempt_{a['attempt_index']}_{a['side']}_{a['outcome']}"
        if n.get("kind")=="shootout_match_score":
            b=n["goal_roles"][0]["score_binding"]
            check(b["event_id"] in n["event_ids"] and b["score_after"]==n["score"]
                  and b["score_beneficiary"]==n["actor"],"match score identity mismatch")
            return f"shootout_match_{n['match_goal_function']}_{b['path_index']}_goal_action"
    if template_id=="score_seesaw" and n.get("seesaw_score") and n.get("node_type")=="anchor":
        b=n["goal_roles"][0]["score_binding"]
        i=b["path_index"]
        check(i==n["score_path_index"] and b["event_id"] in n["event_ids"]
              and b["score_after"]==n["score"] and b["score_beneficiary"]==n["actor"],
              "seesaw score identity mismatch")
        fn=n["seesaw_goal_function"]
        check(fn in {"take_lead","reverse_lead","restore_lead","equalize","extend_lead","reduce_deficit"},
              "invalid seesaw goal function")
        return f"seesaw_{b['score_beneficiary']}_{fn}_{i}_goal_action"
    if n.get("long_relation_core"):
        binding=n["goal_roles"][0]["score_binding"]
        i=binding["path_index"]
        check(type(i) is int and i>0 and i==n.get("score_path_index")
              and binding["event_id"] in n["event_ids"],"long core score identity mismatch")
        return f"relation_{i}_goal_action"
    if n.get("kind") in ("score_state","score_outcome"):
        # State sign describes the scoreboard AFTER a goal, not the goal's
        # narrative function. A continuous lead can contain several distinct
        # score changes. Derive each positive-state goal role from its
        # already bound transition, never from a new clip or a case name.
        # Keep other templates and historical legacy seed roles unchanged.
        if (template_id=="lead_preservation" and n.get("kind")=="score_state"
                and n.get("state_sign")==1 and n.get("node_type")=="anchor"):
            roles=n.get("goal_roles") or []
            check(len(roles)==1,"lead anchor requires one bound goal transition")
            b=roles[0].get("score_binding") or {}
            i=b.get("path_index")
            check(type(i) is int and i>0 and i==n.get("score_path_index"),
                  "lead anchor score transition identity mismatch")
            check(b.get("score_after")==n.get("score") and b.get("event_id") in n.get("event_ids",[]),
                  "lead anchor score/event binding mismatch")
            actor=n.get("actor")
            beneficiary=b.get("score_beneficiary")
            check(actor in {"team_1","team_2"} and beneficiary in {"team_1","team_2"},
                  "lead anchor requires bound teams")
            def scores(value):
                parts=str(value).split(":")
                check(len(parts)==2 and all(p.isdigit() for p in parts),"invalid bound score")
                return tuple(int(p) for p in parts)
            before,after=scores(b.get("score_before")),scores(b.get("score_after"))
            delta=tuple(a-z for a,z in zip(after,before))
            check(delta in {(1,0),(0,1)},"not a single-goal score transition")
            scoring_side=delta.index(1)
            subject_side=scoring_side if actor==beneficiary else 1-scoring_side
            pre=before[subject_side]-before[1-subject_side]
            post=after[subject_side]-after[1-subject_side]
            check(post>0,"lead anchor contradicts bound score transition")
            if pre==0 and actor==beneficiary:
                return "go_ahead_goal_action"
            check(pre>0,"lead anchor has incompatible previous score")
            if actor==beneficiary:
                return f"lead_extend_{i}_goal_action"
            return f"opponent_reduce_lead_{i}_goal_action"
        if (template_id=="equalization" and n.get("catchup_long_score")
                and n.get("node_type")=="anchor"):
            from score_state_patterns import _score
            roles=n.get("goal_roles") or []
            check(len(roles)==1,"pursuit anchor requires one score binding")
            b=roles[0].get("score_binding") or {}
            i=b.get("path_index")
            check(type(i) is int and i>0 and i==n.get("score_path_index")
                  and b.get("score_after")==n.get("score")
                  and b.get("event_id") in n.get("event_ids",[]),
                  "pursuit anchor score identity mismatch")
            actor=n.get("actor")
            beneficiary=b.get("score_beneficiary")
            check(actor in {"team_1","team_2"} and beneficiary in {"team_1","team_2"},
                  "pursuit anchor requires bound teams")
            before,after=_score({"score":b.get("score_before")}),_score({"score":b.get("score_after")})
            delta=tuple(a-z for a,z in zip(after,before))
            check(delta in {(1,0),(0,1)},"invalid pursuit score transition")
            scoring_side=delta.index(1)
            subject_side=scoring_side if actor==beneficiary else 1-scoring_side
            pre=before[subject_side]-before[1-subject_side]
            post=after[subject_side]-after[1-subject_side]
            if pre==0 and post<0 and actor!=beneficiary:
                return "opponent_opening_goal_action"
            if pre<0 and post==0 and actor==beneficiary:
                return "equalizer_goal_action"
            check(pre<0 and post<0,"pursuit anchor outside deficit run")
            return (f"chase_reduce_{i}_goal_action" if actor==beneficiary
                    else f"opponent_extend_{i}_goal_action")
        if (template_id=="late_winner" and n.get("late_winner_score")
                and n.get("node_type")=="anchor"):
            from score_state_patterns import _score
            roles=n.get("goal_roles") or []
            check(len(roles)==1,"late-winner score anchor requires one bound goal")
            b=roles[0].get("score_binding") or {}
            i=b.get("path_index")
            check(type(i) is int and i>0 and i==n.get("score_path_index")
                  and b.get("event_id") in n["event_ids"]
                  and b.get("score_after")==n.get("score"),"late-winner score identity mismatch")
            actor,beneficiary=n.get("actor"),b.get("score_beneficiary")
            check(actor in {"team_1","team_2"} and beneficiary in {"team_1","team_2"},
                  "late-winner score requires bound teams")
            before,after=_score({"score":b["score_before"]}),_score({"score":b["score_after"]})
            delta=tuple(a-z for a,z in zip(after,before))
            check(delta in {(1,0),(0,1)},"invalid late-winner score increment")
            side=delta.index(1) if actor==beneficiary else 1-delta.index(1)
            pre,post=before[side]-before[1-side],after[side]-after[1-side]
            check((post>0)-(post<0)==n.get("state_sign"),"late-winner score sign mismatch")
            if n.get("decisive_goal"):
                check(actor==beneficiary and pre==0 and post==1,"invalid decisive goal")
                return "decisive_late_winner_goal_action"
            if actor==beneficiary:
                kind=("recover_deficit" if post<0 else "equalize" if post==0
                      else "take_lead" if pre<=0 else "extend_lead")
                return f"winner_{kind}_{i}_goal_action"
            kind=("reduce_lead" if post>0 else "equalize" if post==0
                  else "take_lead" if pre>=0 else "extend_lead")
            return f"opponent_{kind}_{i}_goal_action"
        if (template_id=="big_win" and n.get("big_win_score")
                and n.get("node_type")=="anchor"):
            from score_state_patterns import _score
            roles=n.get("goal_roles") or []
            check(len(roles)==1,"big-win score anchor requires one bound goal")
            b=roles[0].get("score_binding") or {}
            i=b.get("path_index")
            check(type(i) is int and i>0 and i==n.get("score_path_index")
                  and b.get("event_id") in n["event_ids"]
                  and b.get("score_after")==n.get("score"),"big-win score identity mismatch")
            actor,beneficiary=n.get("actor"),b.get("score_beneficiary")
            check(actor in {"team_1","team_2"} and beneficiary in {"team_1","team_2"},
                  "big-win score requires bound teams")
            before,after=_score({"score":b.get("score_before")}),_score({"score":b.get("score_after")})
            delta=tuple(a-z for a,z in zip(after,before))
            check(delta in {(1,0),(0,1)},"invalid big-win score increment")
            scoring_side=delta.index(1)
            side=scoring_side if actor==beneficiary else 1-scoring_side
            pre=before[side]-before[1-side]
            post=after[side]-after[1-side]
            check((post>0)-(post<0)==n.get("state_sign"),"big-win score sign mismatch")
            if actor==beneficiary:
                kind=("recover_deficit" if post<0 else "equalize" if post==0
                      else "take_lead" if pre<=0 else "extend_lead")
                return f"winner_{kind}_{i}_goal_action"
            kind=("reduce_lead" if post>0 else "equalize" if post==0
                  else "take_lead" if pre>=0 else "extend_lead")
            return f"opponent_{kind}_{i}_goal_action"
        return {-1:"opponent_opening_goal_action",0:"equalizer_goal_action",
                1:"go_ahead_goal_action"}.get(n.get("state_sign"),"scoring_goal_action")
    return n.get("predicate") or "required_path_context"

def _alternating_goal_ids(n,evidence):
    """Goal action identity is independent of the optional score binding."""
    if not (n.get("required") and n.get("node_type")=="anchor"
            and n.get("predicate")=="attacking_threat"
            and any(r.get("goal_kind")=="ordinary_goal_annotation"
                    and r.get("attacking_team")==n.get("actor")
                    and not r.get("role_conflict") for r in n.get("goal_roles",[]))):
        return []
    from goal_role_semantics import is_goal, cancelled_goal
    return [eid for eid in n["event_ids"] if is_goal(evidence["atoms"][eid])
            and evidence["atoms"][eid].get("broadcast_phase")=="LIVE"
            and not cancelled_goal(evidence["atoms"][eid])]


def _layered_phase(graph):
    return graph["template_id"]=="threat_phase_change" and graph.get("composition_policy")=="layered_phase_anchors"


def _sustained_threat(graph):
    return graph["template_id"]=="sustained_threat" and graph.get("composition_policy") in {
        "sustained_threat_role_bound_development","sustained_threat_multiphase_development"}


def _adjudication_story(graph):
    return graph["template_id"]=="adjudication_turning_point" and graph.get("composition_policy")=="adjudication_reviewed_window_turning_point"

def _red_card_story(graph):
    return graph["template_id"]=="red_card_restructuring" and graph.get("composition_policy")=="red_card_observed_response_arc"

def _player_story(graph):
    return (graph["template_id"]=="player_threat_to_goal"
            and graph.get("composition_policy")=="player_identity_bound_threat_then_goal")

def _phase_goal_ids(n,evidence):
    if not (n.get("required") and n.get("node_type")=="anchor"):
        return []
    from goal_role_semantics import is_goal, cancelled_goal
    ids=n.get("phase_goal_event_ids",[])
    check(len(ids)<=1 and all(eid in n["event_ids"] and
          is_goal(evidence["atoms"][eid]) and not cancelled_goal(evidence["atoms"][eid])
          and evidence["atoms"][eid]["broadcast_phase"]=="LIVE" for eid in ids),
          "invalid layered phase goal identity")
    return ids


def _native_node_role(n,graph,evidence):
    if _layered_phase(graph):
        ids=_phase_goal_ids(n,evidence)
        if ids:
            return "phase_"+ids[0]+"_goal_action"
    if _sustained_threat(graph):
        ids=_phase_goal_ids(n,evidence)
        if ids:return "sustained_"+ids[0]+"_goal_action"
    if graph["template_id"]=="alternating_threats":
        ids=_alternating_goal_ids(n,evidence)
        if len(ids)==1:
            return "threat_"+ids[0]+"_goal_action"
    return _role(n,graph["template_id"])


def _node_summary(n):
    return {k:deepcopy(n[k]) for k in ("node_id","node_type","kind","predicate","actor","actor_role",
        "required","score","state_sign","score_beneficiary","actor_hypothesis","event_ids","media_windows",
        "action_time_interval","observation_task_ids","localization_status") if k in n}

def _span(r,duration):
    a,b=r.get("media_in"),r.get("media_out")
    check(number(a) and number(b) and 0<=a<b<=duration,"invalid seed media span")
    return [a,b]

def compact_story_context(graph,rows,tasks,evidence):
    """First alphabetic plan field survives the original P1 9000-char cap.

    Keep explicit template/goal/subjects even when the full plan is long.
    Goal transitions are from R3 score bindings, never inferred from team
    identity or a generic goal label.
    """
    goals=[]
    for n in graph["nodes"]:
        if not n["required"]:
            continue
        # Tactical alternation has no required scoreboard transitions.
        # Keep goal-action identities separately; do not promote a tentative
        # score binding (or a missing whole-match score) into a required goal.
        for role in ([] if graph["template_id"]=="alternating_threats" or _layered_phase(graph) or _sustained_threat(graph) else n.get("goal_roles",[])):
            b=role.get("score_binding") or {}
            if b.get("score_before") and b.get("score_after"):
                goals.append({"node_id":n["node_id"],"score_before":b["score_before"],
                    "score_after":b["score_after"],"confirmation_t_sec":b.get("confirmation_t_sec"),
                    "action_t_sec":b.get("action_t_sec"),"event_id":b.get("event_id")})
        for t in tasks:
            if n["node_type"]=="missing" and t["task_id"] in n.get("observation_task_ids",[]) and t.get("task_type")=="missing_goal_localization":
                goals.append({"node_id":n["node_id"],"score_before":t["score_before"],
                    "score_after":t["score_after"],"confirmation_t_sec":t["confirmation_t_sec"],
                    "search_interval":t["search_interval"],"task_id":t["task_id"]})
    # Full graph/EDL remains separately available. Only include compact
    # chain IDs/known membership, not unsupported causal claims.
    required=[{"node_id":n["node_id"],"type":n["node_type"],
               "role":_native_node_role(n,graph,evidence) if n["node_type"] in {"anchor","missing"} else n["node_type"],
               "actor":n.get("actor"),"score":n.get("score"),
               "segment_ids":[r["segment_id"] for r in rows if n["node_id"] in r["required_story_node_ids"]]}
              for n in graph["nodes"] if n["required"]]
    context={"schema":"r3_agent_story_context_v1","template_id":graph["template_id"],
             "category":graph["category"],"subtype":graph["subtype"],
             "narrative_goal":deepcopy(graph["narrative_goal"]),"subjects":deepcopy(graph["subjects"]),
             "teams":deepcopy(evidence.get("teams",{})),
             "goal_targets":goals,"required_nodes":required,
             "chain_ids":list(dict.fromkeys(c for r in rows for c in r.get("short_chain_ids",[]))),
             "observation_task_ids":[t["task_id"] for t in tasks],
             "causal_relations_are_hypotheses":True}
    if graph["template_id"]=="alternating_threats" or _layered_phase(graph) or _sustained_threat(graph):
        context["goal_actions"]=[{"event_id":r["goal_event_id"],"segment_id":r["segment_id"],
            "action_t_sec":r["goal_anchor_t_sec"],"role":r["role"],
            "first_live_verified":False} for r in rows if r.get("goal_identity_basis")]
        context["score_binding_policy"]="tactical goal actions required; score transitions not required by this template"
    # Preserve the full structured context for Critic; put the essential
    # template fields in a separately bounded alphabetically early field.
    return context

def adapt(graph,initial,legacy,tasks,context,evidence,events,*,seed="auto"):
    check(graph["schema"]=="sportscausal_story_graph_v1" and
          graph["video_id"]==evidence["video_id"] and graph["input_tier"]==evidence["input_tier"],
          "R3 source mismatch")
    check(graph.get("first_live_verified") is False and graph.get("release_authorized") is False,
          "unexpected R3 release state")
    check(seed in {"auto","r3","legacy"},"unknown seed option")
    if graph["template_id"]=="adjudication_turning_point":
        check(_adjudication_story(graph) and graph.get("adapter_authorized") is True
              and graph.get("historical_review_reuse",{}).get("first_live_verified") is False
              and not any(n["node_type"]=="missing" for n in graph["nodes"]), "adjudication localization/reuse gate closed")
    if graph["template_id"]=="red_card_restructuring":
        check(_red_card_story(graph) and graph.get("adapter_authorized") is True
              and not any(n["node_type"]=="missing" for n in graph["nodes"]), "red-card preview gate closed")
    use_legacy=seed=="legacy" or (seed=="auto" and graph["agent_seed"]["file"]=="legacy_seed.json")
    if use_legacy:
        check(graph["template_id"]=="comeback" and isinstance(legacy,dict),"native comeback seed required")
        # Preserve historical role semantics and exact source windows.
        # Native scoreboard-confirmation rows and title placeholders are
        # not live action footage; the immutable plan remains separate.
        source=[r for r in legacy["edl"] if r.get("shot_kind")=="live"]
        basis="legacy_action_candidates"
    else:
        source=initial
        basis="r3_anchor_materials"
    nodes={n["node_id"]:n for n in graph["nodes"]}
    check(len(nodes)==len(graph["nodes"]),"duplicate story nodes")
    rows=[]; previous=0; seen=set()
    for i,r in enumerate(source,1):
        w=_span(r,evidence["duration_sec"])
        sid=r["segment_id"]
        check(sid not in seen and previous<=w[0],"duplicate or nonchronological seed")
        seen.add(sid); previous=w[1]
        if use_legacy:
            bound=[n["node_id"] for n in nodes.values() if n["required"] and
                   any(overlap(w,x) for x in n.get("media_windows",[]))]
            # Historical event IDs may be synthetic adapters. Keep them as
            # provenance, separately attach native source atoms by PTS.
            event_ids=[a["event_id"] for a in sorted(evidence["atoms"].values(),key=lambda a:a["t"])
                       if w[0]<=a["t"]<w[1]]
        else:
            bound=list(r["story_node_ids"])
            check(set(bound)<=set(nodes),"unbound R3 segment node")
            event_ids=list(r["event_ids"])
            check(all(eid in evidence["atoms"] and overlap(w,evidence["atoms"][eid]["window"])
                      for eid in event_ids),"unbound R3 event")
        # The same physical segment may represent several semantic nodes.
        required=[nid for nid in bound if nodes[nid]["required"]]
        anchors=[nid for nid in required if nodes[nid]["node_type"]=="anchor"]
        role=r.get("role") if use_legacy else (_role(nodes[anchors[0]],graph["template_id"]) if anchors else "story_context")
        goal_atom_ids=[]
        if not use_legacy and graph["template_id"]=="alternating_threats":
            goal_atom_ids=list(dict.fromkeys(eid for nid in anchors
                for eid in _alternating_goal_ids(nodes[nid],evidence)
                if eid in event_ids and w[0]<=evidence["atoms"][eid]["t"]<=w[1]))
            check(len(goal_atom_ids)<=1,"multiple distinct goal annotations in one threat row")
            if goal_atom_ids:
                role="threat_"+goal_atom_ids[0]+"_goal_action"
        if not use_legacy and _layered_phase(graph):
            goal_atom_ids=list(dict.fromkeys(eid for nid in anchors
                for eid in _phase_goal_ids(nodes[nid],evidence)
                if eid in event_ids and w[0]<=evidence["atoms"][eid]["t"]<=w[1]))
            check(len(goal_atom_ids)<=1,"multiple distinct goal annotations in one phase row")
            if goal_atom_ids:
                role="phase_"+goal_atom_ids[0]+"_goal_action"
        if not use_legacy and _sustained_threat(graph):
            goal_atom_ids=list(dict.fromkeys(eid for nid in anchors
                for eid in _phase_goal_ids(nodes[nid],evidence)
                if eid in event_ids and w[0]<=evidence["atoms"][eid]["t"]<=w[1]))
            check(len(goal_atom_ids)<=1,"multiple distinct goals in sustained threat row")
            if goal_atom_ids:role="sustained_"+goal_atom_ids[0]+"_goal_action"
        if not use_legacy and _red_card_story(graph):
            from goal_role_semantics import is_goal,cancelled_goal
            from story_materializer import windows_for
            ns=[nodes[nid] for nid in anchors]
            check(ns and [z["window"] for z in windows_for(evidence,event_ids)]==[w],"red-card source windows mismatch")
            gs=[n for n in ns if n.get("kind") in {"pre_score","post_score"}]
            ds=[n for n in ns if n.get("kind")=="dismissal"]
            check(len(gs)<=1 and len(ds)<=1 and not (gs and ds),"mixed red-card score/dismissal")
            check(not any(cancelled_goal(evidence["atoms"][eid]) or evidence["atoms"][eid]["type"]=="Full_time" for eid in event_ids),
                  "unlocalized cancellation or terminal marker in red-card seed")
            if gs:
                n=gs[0];eid=n["goal_event_id"]
                check(eid in event_ids and is_goal(evidence["atoms"][eid]) and not cancelled_goal(evidence["atoms"][eid])
                      and w[0]<=evidence["atoms"][eid]["t"]<=w[1],"red-card score anchor mismatch")
                goal_atom_ids=[eid];role=_role(n,graph["template_id"])
            elif ds:
                n=ds[0]
                check(n["dismissal"]["dismissed_team"]==n["actor"] and set(n["event_ids"])<=set(event_ids)
                      and n["dismissal"]==graph["source_candidate"]["dismissal"],"red-card dismissal mismatch")
                role=_role(n,graph["template_id"])
            else:
                n=next((n for n in ns if n.get("kind") in {"pre_keeper","post_keeper"}),ns[0])
                role=_role(n,graph["template_id"])
        if not use_legacy and _adjudication_story(graph):
            from goal_role_semantics import is_goal,cancelled_goal
            ns=[nodes[nid] for nid in anchors]
            ds=[n for n in ns if n.get("kind")=="adjudication_setback"]
            gs=[n for n in ns if n.get("kind") in {"prior_score_context","effective_score_outcome"}]
            check(len(ds)+len(gs)==1,"mixed or missing adjudication anchor")
            if ds:
                n=ds[0];reuse=graph["historical_review_reuse"]
                check(n["historical_review_reuse"]==reuse and r.get("historical_review_reuse")==reuse
                      and w==reuse["media_window"] and set(n["event_ids"])==set(event_ids)
                      and all(cancelled_goal(evidence["atoms"][x]) for x in n["cancelled_goal_context_ids"])
                      and n["score_increment"] is False,"adjudication reviewed material mismatch")
            else:
                n=gs[0];eid=n["goal_event_id"];a=evidence["atoms"][eid]
                check(eid in event_ids and is_goal(a) and not cancelled_goal(a)
                      and a["broadcast_phase"]=="LIVE" and w[0]<=a["t"]<=w[1], "invalid adjudication effective goal")
                goal_atom_ids=[eid]
            role=_role(n,graph["template_id"])
        if not use_legacy and _player_story(graph):
            from goal_role_semantics import is_goal,cancelled_goal
            goal_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("kind")=="player_goal"]
            for n in goal_nodes:
                eid=n["goal_event_id"]
                check(n["focal_player"]==graph["focal_player"] and eid in n["event_ids"]
                      and is_goal(evidence["atoms"][eid]) and not cancelled_goal(evidence["atoms"][eid])
                      and evidence["atoms"][eid]["broadcast_phase"]=="LIVE",
                      "invalid focal player goal")
            goal_nodes=[n for n in goal_nodes if n["goal_event_id"] in event_ids
                        and w[0]<=evidence["atoms"][n["goal_event_id"]]["t"]<=w[1]]
            check(len(goal_nodes)<=1,"multiple distinct focal player goals in one row")
            if goal_nodes:
                n=goal_nodes[0];goal_atom_ids=[n["goal_event_id"]]
                role=_role(n,graph["template_id"])
        # Only the physical row containing the bound goal may carry its
        # goal role. Other disjoint members retain context and protection.
        if not use_legacy and graph.get("operator")=="long_relation_narrative":
            goal_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("long_relation_core")
                        and nodes[nid]["goal_roles"][0]["score_binding"]["event_id"] in event_ids]
            check(len(goal_nodes)<=1,"multiple distinct goal cores in one physical row")
            if goal_nodes:
                role=_role(goal_nodes[0],graph["template_id"])
            elif any(nodes[nid].get("long_relation_core") for nid in anchors):
                role="relation_core_context"
        if (not use_legacy and graph["template_id"]=="big_win"
                and graph.get("composition_policy")=="big_win_full_score_development"):
            goal_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("big_win_score")
                        and nodes[nid]["goal_roles"][0]["score_binding"]["event_id"] in event_ids]
            check(len(goal_nodes)<=1,"multiple distinct big-win goals in one physical row")
            if goal_nodes:
                role=_role(goal_nodes[0],graph["template_id"])
            elif any(nodes[nid].get("big_win_score") for nid in anchors):
                role="big_win_goal_build_up_context"
        if (not use_legacy and graph["template_id"]=="late_winner"
                and graph.get("composition_policy") in {"late_winner_decisive_transition_closure","late_winner_focused_decisive_arc"}):
            goal_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("late_winner_score")
                        and nodes[nid]["goal_roles"][0]["score_binding"]["event_id"] in event_ids]
            check(len(goal_nodes)<=1,"multiple distinct late-winner goals in one physical row")
            if goal_nodes:
                role=_role(goal_nodes[0],graph["template_id"])
            elif any(nodes[nid].get("late_winner_score") for nid in anchors):
                role="late_winner_goal_build_up_context"
        if (not use_legacy and graph["template_id"]=="score_seesaw"
                and graph.get("composition_policy")=="score_seesaw_symmetric_leader_runs"):
            score_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("seesaw_score")]
            goal_nodes=[n for n in score_nodes if n["goal_roles"][0]["score_binding"]["event_id"] in event_ids]
            check(len(goal_nodes)<=1,"multiple distinct seesaw goals in one row")
            if goal_nodes:
                n=goal_nodes[0]
                role=_role(n,graph["template_id"])
                goal_atom_ids=[n["goal_roles"][0]["score_binding"]["event_id"]]
            elif score_nodes:
                role="seesaw_goal_build_up_context"
        kick=None
        if (not use_legacy and graph["template_id"]=="penalty_shootout"
                and graph.get("composition_policy")=="shootout_independent_score_final_tied_arc"):
            kick_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("kind")=="shootout_attempt"]
            match_nodes=[nodes[nid] for nid in anchors if nodes[nid].get("kind")=="shootout_match_score"]
            check(len(kick_nodes)<=1 and not (kick_nodes and match_nodes),"mixed shootout/match material")
            if kick_nodes:
                n=kick_nodes[0];kick=n["attempt"]
                check(kick["action_event_id"] in event_ids and w[0]<=kick["action_t_sec"]<=w[1]
                      and set(kick["event_ids"])==set(event_ids),"shootout physical anchor mismatch")
                role=_role(n,graph["template_id"])
            elif match_nodes:
                goals=[n for n in match_nodes if n["goal_roles"][0]["score_binding"]["event_id"] in event_ids]
                check(len(goals)<=1,"multiple match goal identities")
                if goals:
                    role=_role(goals[0],graph["template_id"])
                    goal_atom_ids=[goals[0]["goal_roles"][0]["score_binding"]["event_id"]]
                else:
                    role="shootout_match_goal_build_up_context"
        check(isinstance(role,str) and role,"missing native role")
        row={**deepcopy(r),"segment_id":sid,"video_id":graph["video_id"],"event_ids":event_ids,
             "story_node_ids":bound,"required_story_node_ids":required,
             "story_anchor":False,"role":role,"beat":r.get("beat") or role,
             "shot_kind":"live","is_replay":False,"include_in_cut":True,
             "preview_only":True,"first_live_verified":False,"first_live_status":"NOT_VERIFIED",
             "verification_status":"draft","edl_index":i,"narrative_order":i,
             "source_media_order":w[0],"adapter_seed_basis":basis}
        if kick is not None:
            row.update(score_domain="shootout",shootout_attempt_index=kick["attempt_index"],
                       shootout_action_event_id=kick["action_event_id"],shootout_action_t_sec=kick["action_t_sec"],
                       shootout_taker_team=kick["side"],shootout_outcome=kick["outcome"],
                       shootout_score_before=deepcopy(kick["shootout_score_before"]),
                       shootout_score_after=deepcopy(kick["shootout_score_after"]),
                       shootout_decisive=kick["decisive"],tactical_role="shootout_attempt",beat=role)
        if goal_atom_ids:
            row.update(goal_anchor_t_sec=evidence["atoms"][goal_atom_ids[0]]["t"],
                       goal_event_id=goal_atom_ids[0],tactical_role=(
                           "scoring_outcome" if (graph["template_id"] in {"score_seesaw","penalty_shootout"} or _player_story(graph) or _adjudication_story(graph) or _red_card_story(graph) or
                               (_layered_phase(graph) and any(
                               nodes[nid].get("kind")=="phase_transition_score" for nid in anchors)) or
                               (_sustained_threat(graph) and any(nodes[nid].get("kind")=="sustained_score_outcome" for nid in anchors)))
                           else "attacking_threat"),
                       goal_identity_basis="live_goal_annotation_not_visual_verification",
                       beat=role)
        if use_legacy:
            row["legacy_event_ids"]=deepcopy(r.get("event_ids",[]))
        rows.append(row)
    check(bool(rows),"no playable seed rows")
    # Original P1 pairs EDL semantic anchors, not graph nodes. Select one
    # representative *existing* segment per localized anchor; preserve every
    # material and all graph memberships, never create a virtual video row.
    anchor_bindings=[]
    for n in nodes.values():
        if n["node_type"]!="anchor" or not n["required"]:
            continue
        matches=[r for r in rows if n["node_id"] in r["required_story_node_ids"]]
        check(matches,"required localized anchor not represented in seed: "+n["node_id"])
        t=n.get("anchor_t")
        selected=next((r for r in matches if number(t) and r["media_in"]<=t<=r["media_out"]),matches[0])
        selected["story_anchor"]=True
        anchor_bindings.append({"node_id":n["node_id"],"segment_id":selected["segment_id"],
                                "all_segment_ids":[r["segment_id"] for r in matches]})
    if graph["template_id"]=="penalty_shootout" and graph.get("composition_policy")=="shootout_independent_score_final_tied_arc":
        ledger=graph["source_candidate"]["shootout_state"]["attempts"]
        kicks=[r for r in rows if r.get("score_domain")=="shootout"]
        check([r["shootout_attempt_index"] for r in kicks]==[a["attempt_index"] for a in ledger]
              and all(r["story_anchor"] for r in kicks) and kicks[-1]["shootout_decisive"]
              and rows[-1] is kicks[-1],"shootout ledger not preserved by native seed")
    task_index={t["task_id"]:t for t in tasks}
    check(len(task_index)==len(tasks) and all(t["video_id"]==graph["video_id"] for t in tasks),
          "task source mismatch")
    missing=[]
    for n in nodes.values():
        if n["node_type"]=="missing":
            ids=n.get("observation_task_ids",[])
            check(bool(ids) and set(ids)<=set(task_index),"missing node without bound task")
            missing.append({"node":_node_summary(n),"tasks":[deepcopy(task_index[i]) for i in ids]})
    # Preserve original nonlive rows for P2 replay exclusion; legacy broad
    # candidate spans may overlap them. Flag actual overlaps, never silently
    # trim historical windows or turn them into verified footage.
    nonlive=[]
    for e in events:
        if known_nonlive(e):
            w=event_window(e,evidence["duration_sec"])
            if w:
                nonlive.append((e["event_id"],w[0]))
    conflicts=[{"segment_id":r["segment_id"],"replay_event_ids":[eid for eid,w in nonlive
               if overlap([r["media_in"],r["media_out"]],w)]} for r in rows]
    conflicts=[c for c in conflicts if c["replay_event_ids"]]
    teams=evidence.get("teams",{})
    team_names={side:(teams.get(t) or {}).get("name",t) for side,t in (("left","team_1"),("right","team_2"))}
    subject=graph["subjects"][0] if len(graph["subjects"])==1 else None
    side={"team_1":"left","team_2":"right"}.get(subject)
    protagonist={"side":side,"team_name":team_names.get(side),"teams":team_names}
    # The original Story-First extracts this story_plan and template/beats.
    # Keep compact narrative semantics near the beginning; all full R3
    # graph/tasks/short chains remain separately archived for traceability.
    agent_context=compact_story_context(graph,rows,tasks,evidence)
    essential={k:agent_context[k] for k in ("schema","template_id","category","subtype","narrative_goal","subjects","teams")}
    # Conditional restart actors are not observations. Keep the distinction
    # in the actual bounded P1 prompt, not only in a separately archived task.
    hypotheses=[deepcopy(n["actor_hypothesis"]) for n in nodes.values()
                if n.get("actor_hypothesis")]
    if graph.get("operator")=="long_relation_narrative":
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["context_policy"]="Search the full source event interval for useful tactical development and responses; do not assume continuity or fill elapsed time for its own sake."
    if graph.get("composition_policy")=="alternating_run_representatives":
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=[
            {"node_id":n["node_id"],"actor":n["actor"],"run_index":n["run_index"],
             "segment_ids":[r["segment_id"] for r in rows if n["node_id"] in r["required_story_node_ids"]],
             "selection_reason":n["selection_reason"]}
            for n in nodes.values() if n["required"]]
        essential["goal_actions"]=deepcopy(agent_context["goal_actions"])
        essential["context_policy"]="Search for useful attacking development, defensive responses and changes of threat actor between anchors. Observed threat runs do not prove continuous possession or dominance. Keep goal actions distinct from unlocalized scoreboard changes."
    if _layered_phase(graph):
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["goal_actions"]=deepcopy(agent_context["goal_actions"])
        essential["phases"]=deepcopy(c["phases"])
        essential["switch_search_interval"]=deepcopy(c["switch_search_interval"])
        essential["counter_event_ids"]=deepcopy(c["counter_context_event_ids"])
        essential["initial_story_structure"]=[
            {"node_id":n["node_id"],"actor":n.get("actor"),"phase_index":n.get("phase_index"),
             "score_beneficiary":n.get("score_beneficiary"),"goal_executor":n.get("goal_executor"),
             "role":_native_node_role(n,graph,evidence),
             "segment_ids":[r["segment_id"] for r in rows if n["node_id"] in r["required_story_node_ids"]]}
            for n in nodes.values() if n["required"]]
        essential["context_policy"]="Develop both observed attack phases and the intervening story, not continuous dominance. Preserve contrary evidence; a score beneficiary is not an attacking actor. A search interval is not footage. Do not assume a transition is causal."
    if graph["template_id"]=="lead_preservation" and graph.get("composition_policy")=="lead_pressure_response_closure":
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["terminal_evidence"]=deepcopy(c["terminal_evidence"])
        essential["context_policy"]="Tell how the leading team establishes and preserves the advantage through opponent pressure, actual defensive responses and the annotated full-time closure. A score beneficiary is not a goal executor or attacking actor. Do not infer continuous defense, clearances or causal links from score or aerial contests alone. Terminal score and first-live footage still require independent verification."
    if graph["template_id"]=="equalization" and graph.get("composition_policy")=="equalization_pursuit_anchors":
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["cancelled_attempts"]=[
            {"node_id":n["node_id"],"event_ids":n["cancelled_goal_context_ids"],
             "score_increment":False,"segment_ids":[r["segment_id"] for r in rows
                  if n["node_id"] in r["required_story_node_ids"]]}
            for n in nodes.values() if n.get("cancelled_goal_context_ids")]
        essential["context_policy"]="Develop the trailing team's pursuit from the actual opening deficit to the actual equalizer. Include meaningful attempts, opponent responses and setbacks. A cancelled attempt is not a scoring goal; preserve cancellation context. Stop the story at the equalizer, not necessarily full time. Do not infer continuous pressure or causal influence merely from temporal order. Verify first-live footage and long annotated windows independently."
    if graph["template_id"]=="big_win" and graph.get("composition_policy")=="big_win_full_score_development":
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["terminal_evidence"]=deepcopy(c["terminal_evidence"])
        essential["final_margin"]=c["final_margin"]
        essential["cancelled_attempts"]=[
            {"node_id":n["node_id"],"event_ids":n["cancelled_goal_context_ids"],
             "score_increment":False,"actor":n.get("actor")}
            for n in nodes.values() if n.get("cancelled_goal_context_ids")]
        essential["context_policy"]="Develop the winner's full score progression from opening to full time. Preserve every valid score change including opponent goals, actual attacking development and defensive responses. Cancelled goals do not change score; do not infer an unresolved actor. A large final margin is not proof of continuous dominance. Enriched point-action windows and local support may be incomplete; verify complete goal footage rather than infer causality or use confirmation times as clip boundaries."
    if graph["template_id"]=="late_winner" and graph.get("composition_policy") in {"late_winner_decisive_transition_closure","late_winner_focused_decisive_arc"}:
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["terminal_evidence"]=deepcopy(c["terminal_evidence"])
        essential["decisive_goal_event_id"]=c["decisive_goal"]["event_id"]
        essential["decisive_clock"]={k:deepcopy(c["clock_witness"][k])
            for k in ("basis","elapsed_match_sec_interval")}
        essential["context_policy"]="Tell the preceding match state, meaningful attacking and defensive development, the decisive late go-ahead action, and the final result. Do not confuse a later insurance goal with the winner. Preserve every valid score change; cancelled goals do not change score. Distinguish score beneficiary from execution. Search actual source intervals for missing material, not presumed continuous causality. Clock provenance is not a clipping boundary; verify first-live and complete action separately."
    if graph["template_id"]=="late_winner" and graph.get("composition_policy")=="late_winner_focused_decisive_arc":
        essential["scope_start_score"]=c["scope_start_score"]
        essential["scope_start_path_index"]=c["scope_start_path_index"]
        essential["context_policy"]="Focus on late time pressure, the unresolved match state, meaningful attempts and responses, the decisive scoring action, and the final result. Earlier goals are background evidence, not required clips. Only add earlier episodes if they explain the decisive arc; do not recreate a full comeback or fill time. Preserve selected score anchors and the terminal result, distinguish insurance goals, and verify first-live complete scoring actions independently. Chronology does not prove causality."
    if graph["template_id"]=="score_seesaw" and graph.get("composition_policy")=="score_seesaw_symmetric_leader_runs":
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["leader_runs"]=deepcopy(c["leader_runs"])
        essential["lead_reversal_count"]=c["lead_reversal_count"]
        essential["terminal_evidence"]=deepcopy(c["terminal_evidence"])
        essential["context_policy"]="Both teams are subjects. Preserve all bound score changes, equalizers and true lead reversals, actual attacking and defensive development, and full-time closure. The canonical scoreboard orientation is not a protagonist. Distinguish the score beneficiary from the goal executor. A tie is not a lead reversal. Search for meaningful omitted episodes, not fixed time gaps or already included footage. Do not infer continuous dominance or causality; verify complete first-live action independently."
    if graph["template_id"]=="penalty_shootout" and graph.get("composition_policy")=="shootout_independent_score_final_tied_arc":
        c=graph["source_candidate"];s=c["shootout_state"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["match_score"]=c["match_score"]
        essential["shootout_score"]=deepcopy(s["shootout_score"])
        essential["shootout_winner"]=s["winner"]
        essential["decisive_attempt_index"]=s["decisive_attempt_index"]
        essential["attempt_targets"]=[{"index":r["shootout_attempt_index"],"team":r["shootout_taker_team"],
             "outcome":r["shootout_outcome"],"action_event_id":r["shootout_action_event_id"],
             "segment_id":r["segment_id"],"tally_after":r["shootout_score_after"],
             "decisive":r["shootout_decisive"]} for r in rows if r.get("score_domain")=="shootout"]
        essential["context_policy"]="Both teams are subjects. Develop the final tied match arc and extra time, then preserve every adjudicated shootout attempt in chronological order. Match score and shootout tally are separate; raw score display remains unresolved for shootout. A saved/missed kick can decide the result; do not fabricate a missing Save or count a retake twice. The phase boundary and first-live action are unverified; search for useful omitted evidence, not replay, fabricated celebration, already covered kicks, or post-decision footage."
        essential["phase_boundary_verified"]=False
        essential["attempt_ledger_verified"]=False
        agent_context.update({k:deepcopy(essential[k]) for k in ("match_score","shootout_score","shootout_winner",
                "decisive_attempt_index","attempt_targets","context_policy","phase_boundary_verified","attempt_ledger_verified")})
    if graph["template_id"]=="draw_preservation" and graph.get("composition_policy")=="draw_preservation_pressure_response_closure":
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        check(not essential["goal_targets"],"scoreless draw must not invent scoring goals")
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["terminal_evidence"]=deepcopy(c["terminal_evidence"])
        essential["defending_team"]=c["defending_team"]
        essential["opponent_team"]=c["opponent_team"]
        essential["development_terminal_note"]=bool(graph["development_terminal_note"])
        essential["context_policy"]="Show actual opponent pressure, independent defensive responses, the defending team's own attempts and the final tied state. A rescue-only event is not proof of a preceding shot. Do not assume uninterrupted dominance, causal links, or that a terminal note with conflicting event type is visually confirmed. Preserve opening and terminal evidence; search for omitted narrative value rather than filling time. No scoring goal is required in this scoreless story."
        agent_context.update({k:deepcopy(essential[k]) for k in ("terminal_evidence","defending_team","opponent_team","development_terminal_note","context_policy")})
    if _sustained_threat(graph):
        c=graph["source_candidate"]
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["goal_actions"]=deepcopy(agent_context["goal_actions"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["observed_interval"]=deepcopy(c["observed_interval"])
        essential["unlocalized_score_context"]=[{k:deepcopy(q[k]) for k in
              ("path_index","score_before","score_after","confirmation_t_sec","search_interval")
              if k in q} for q in c["unlocalized_score_context"]]
        essential["context_policy"]="Develop the same team's independently observed attack sequence, tactical buildup, defensive responses, and actual localized outcomes. Do not claim uninterrupted possession, infer attack actors from score beneficiaries, or fill time gaps. Unlocalized score changes are search context only, not goal clips. Preserve all selected strict threats and goal actions. Verify full first-live goal footage; keep unresolved executor roles explicit."
        agent_context.update({k:deepcopy(essential[k]) for k in ("observed_interval","unlocalized_score_context","context_policy")})
        if graph.get("composition_policy")=="sustained_threat_multiphase_development":
            essential["phase_structure"]=[{"phase_index":i,"subject":p["subjects"][0],
                "observed_interval":p["observed_interval"],
                "n_independent_beats":p["n_independent_beats"],
                "n_strict_threat_beats":p["n_strict_threat_beats"],
                "independently_qualified":"candidate_id" in p} for i,p in enumerate(c["phases"],1)]
            essential["phase_boundary_event_ids"]=deepcopy(c["phase_boundary_event_ids"])
            essential["interruption_structure"]=[{"subjects":p["subjects"],"event_ids":p["event_ids"],
                "observed_interval":p["observed_interval"]} for p in c["interruption_runs"]]
            essential["context_policy"]+=" Preserve explicit opponent interruption and phase boundary anchors. Treat subsequent attacks as observed resumption, not direct causal effects or continuous possession."
            agent_context.update({k:deepcopy(essential[k]) for k in
                ("phase_structure","phase_boundary_event_ids","interruption_structure","context_policy")})
    if _red_card_story(graph):
        c=graph["source_candidate"];d=c["dismissal"]
        check(graph["subjects"]==[d["dismissed_team"]] and len([n for n in nodes.values() if n.get("kind")=="dismissal"])==1,
              "red-card protagonist or dismissal mismatch")
        expected={n["goal_event_id"] for n in nodes.values() if n.get("kind") in {"pre_score","post_score"}}
        check(expected=={x["event_id"] for x in agent_context["goal_targets"]}==
              {r["goal_event_id"] for r in rows if r.get("goal_event_id")},"red-card valid goal targets mismatch")
        check(not conflicts,"red-card preview overlaps known nonlive")
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["dismissal"]={k:deepcopy(d[k]) for k in ("event_ids","dismissed_team","dismissed_player_number",
            "opposing_team","window","action_t_sec","annotated_manpower_delta","absolute_player_counts")}
        essential["score_development"]=deepcopy(c["score_development"])
        essential["cancelled_attempts"]=deepcopy(c["cancelled_context"])
        essential["terminal_context"]=deepcopy(c["terminal_context"])
        essential["context_policy"]="Develop the dismissed team's match background, actual dismissal, independently observed attacking and defensive responses and valid score changes. Do not infer absolute player counts, uninterrupted dominance or causal effects. A keeper rescue need not imply an identified opposing shot. Cancelled goals are not scoring targets; do not add one unless both action and actual decision are localized. Never use a coarse full-time annotation as a clip; locate the actual whistle separately. Add only meaningful first-live material; no replay or slow motion."
        agent_context.update({k:deepcopy(essential[k]) for k in ("initial_story_structure","dismissal","score_development",
            "cancelled_attempts","terminal_context","context_policy")})
    if _adjudication_story(graph):
        c=graph["source_candidate"];d=c["decision_setback"]
        ns=[n for n in nodes.values() if n.get("kind")=="adjudication_setback"]
        check(len(ns)==1 and graph["subjects"]==[d["actor"]],"adjudication actor mismatch")
        n=ns[0];cancelled=d["cancelled_goal_event_id"]
        expected={q["goal_event_id"] for q in nodes.values() if q.get("kind") in {"prior_score_context","effective_score_outcome"}}
        check({x["event_id"] for x in agent_context["goal_targets"]}==expected and cancelled not in expected,
              "cancelled goal in score targets or valid goals missing")
        check({r["goal_event_id"] for r in rows if r.get("goal_event_id")}==expected,"adjudication goal rows missing")
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["initial_story_structure"]=deepcopy(agent_context["required_nodes"])
        essential["cancelled_attempts"]=[{"node_id":n["node_id"],"event_ids":n["cancelled_goal_context_ids"],
            "decision_event_ids":n["decision_event_ids"],"score_increment":False,
            "score_before":c["score_before_decision"],"score_after":c["score_after_decision"],
            "segment_ids":[r["segment_id"] for r in rows if n["node_id"] in r["required_story_node_ids"]]}]
        essential["adjudication_score_development"]=[c["score_before_decision"],c["score_after_decision"],c["score_after_effective_goal"]]
        essential["historical_review_reuse"]=deepcopy(graph["historical_review_reuse"])
        essential["context_policy"]="Tell the adjudication setback and subsequent observed score change, not just the equalizer. Preserve the actual decision and disallowed goal as a non-scoring event. Preserve valid score anchors. Explore meaningful intervening developments without inventing referee error, controversy, causal effects, or continuous possession. Do not add replay or slow motion. Historical human review applies to the exact old window, not first-live certification or newly added material."
        agent_context.update({k:deepcopy(essential[k]) for k in ("initial_story_structure","cancelled_attempts","adjudication_score_development","historical_review_reuse","context_policy")})
    if _player_story(graph):
        c=graph["source_candidate"];p=graph["focal_player"]
        check(c["player"]==p and graph["subjects"]==[p["team"]],"focal player source mismatch")
        essential["focal_player"]=deepcopy(p)
        essential["goal_targets"]=deepcopy(agent_context["goal_targets"])
        essential["goal_actions"]=[{"event_id":r["goal_event_id"],"segment_id":r["segment_id"],
            "action_t_sec":r["goal_anchor_t_sec"],"role":r["role"],"first_live_verified":False}
            for r in rows if r.get("goal_identity_basis")]
        check({x["event_id"] for x in essential["goal_actions"]}==
              {g["event_id"] for g in c["scoring_goals"]},"focal goals not preserved")
        essential["initial_story_structure"]=[{"node_id":n["node_id"],"role":_native_node_role(n,graph,evidence),
            "player_action_event_ids":deepcopy(n["player_action_event_ids"]),
            "segment_ids":[r["segment_id"] for r in rows if n["node_id"] in r["required_story_node_ids"]]}
            for n in nodes.values() if n["required"]]
        essential["other_score_context"]=[{k:deepcopy(b[k]) for k in
            ("event_id","score_beneficiary","score_before","score_after","action_t_sec")}
            for b in c["other_score_context"]]
        essential["observed_interval"]=deepcopy(c["observed_interval"])
        essential["context_policy"]="Develop the focal player (team and shirt number), not the whole team's highlights. Keep independent earlier threats and the focal player's valid scoring actions. Teammate or opponent goals are optional match context, not focal goals. Search for role-supported buildup, responses and setbacks with genuine narrative value; do not attribute co-window context to the player or infer identity from score, adjacency or elapsed time. Verify first-live action and player identity independently."
        agent_context.update({k:deepcopy(essential[k]) for k in ("focal_player","goal_actions",
            "initial_story_structure","other_score_context","observed_interval","context_policy")})
        protagonist["player_number"]=p["number"]
    if hypotheses:
        essential["unverified_actor_hypotheses"]=hypotheses
        essential["hypothesis_policy"]="Hypothesized team is not observed execution; verify from source footage independently before accepting."
    plan={"a_story_template_context":essential,"agent_story_context":agent_context,
          "schema_version":"r3_legacy_agent_input_v1","algorithm":"R3",
          "template_id":graph["template_id"],"template_name":graph["subtype"],
          "template":{"category":graph["category"],"subtype":graph["subtype"],
                      "narrative_goal":graph["narrative_goal"],"subjects":graph["subjects"],
                      "narrative_edges":[{k:edge[k] for k in ("from","to","edge_type","relation","causal_verified") if k in edge}
                                         for edge in graph.get("edges",[]) if edge.get("selected") is not False]},
          "title":graph["subtype"],"match_id":graph["video_id"],"protagonist":protagonist,
          "beats":[{**_node_summary(n),"role":_native_node_role(n,graph,evidence) if n["node_type"] in {"anchor","missing"} else n["node_type"]}
                   for n in nodes.values() if n["required"] or n["node_type"]=="transition"],
          "story_tier":graph["input_tier"],"missing_evidence":missing,
          "segments":deepcopy(rows),"edl":deepcopy(rows),"candidate_edl":deepcopy(rows),
          "render_ready_edl":[],"render_ready":False,"first_live_verified":False,
          "release_authorized":False,"verification_status":"not_render_ready",
          "r3_adapter":{"schema":SCHEMA,"story_id":graph["story_id"],"seed_basis":basis,
                        "input_tier":graph["input_tier"],"anchor_bindings":anchor_bindings,
                        "missing_node_ids":[m["node"]["node_id"] for m in missing]}}
    check(len(json.dumps({"a_story_template_context":essential},ensure_ascii=False,sort_keys=True))<9000,
          "essential story template exceeds original P1 cap")
    return {"schema":SCHEMA,"plan":plan,"edl":rows,"anchor_bindings":anchor_bindings,
            "missing":missing,"graph":deepcopy(graph),"context_pool":deepcopy(context),
            "observation_tasks":deepcopy(tasks),"predicted_short_chains":deepcopy(evidence["chains"]),
            "seed_basis":basis,"annotated_nonlive_overlaps":conflicts,
            "duration_sec":sum(r["media_out"]-r["media_in"] for r in rows),
            "first_live_verified":False,"release_authorized":False}

def load_adapter(story_dir,evidence_path,events_path,seed="auto"):
    d=Path(story_dir)
    e=read(evidence_path)
    events=validate_source_events(e,read(events_path))
    g=read(d/"story_graph.json")
    legacy_path=d/"legacy_seed.json"
    legacy=read(legacy_path) if legacy_path.is_file() else None
    if legacy is not None:
        check(sha(legacy_path)==g["legacy_seed"]["sha256"],"legacy byte hash mismatch")
    bundle=adapt(g,read(d/"initial_edl.json"),legacy,read(d/"observation_tasks.json"),
                 read(d/"context_pool.json"),e,events,seed=seed)
    bundle["input_hashes"]={str(p):sha(p) for p in [Path(evidence_path),Path(events_path),
        d/"story_graph.json",d/"initial_edl.json",d/"observation_tasks.json",d/"context_pool.json"]
        +([legacy_path] if legacy_path.is_file() else [])}
    return bundle,events

def prepare_original_p1(bundle,events,out,algo_dir):
    # Actual original functions; no model or video operations.
    sys.path.insert(0,str(Path(algo_dir).resolve()))
    from story_video_agent_v3.story_first_hypotheses import adjacent_story_anchor_pairs
    from story_video_agent_v3.story_first_search import discover_story_first
    from story_video_agent_v3.fresh_e2e_cli import validate_render_rows
    rows=validate_render_rows(bundle["edl"])
    pairs=adjacent_story_anchor_pairs(rows)
    pool=discover_story_first(edl=rows,story_plan=bundle["plan"],events=events,
         source_sha=None,out_dir=Path(out)/"original_p1",api=None,data_tier=bundle["graph"]["input_tier"])
    return {"pairs":pairs,"intervals":pool["intervals"],"proposals":len(pool["proposals"]),
            "http_calls":0,"p1_function":"story_first_search.discover_story_first",
            "missing_nodes_not_p1_anchors":[m["node"]["node_id"] for m in bundle["missing"]]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("story-dir","evidence","events","algo-dir","out-dir"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--seed",choices=["auto","r3","legacy"],default="auto")
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args()
    bundle,events=load_adapter(a.story_dir,a.evidence,a.events,a.seed)
    check(a.allow_dev or bundle["graph"]["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development evidence requires explicit opt-in")
    check(a.allow_dev or not bundle["graph"].get("development_terminal_note"),
          "terminal note conflict requires development opt-in")
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=False)
    write(out/"story_plan.json",bundle["plan"])
    write(out/"candidate_edl.json",bundle["edl"])
    write(out/"adapter_bundle.json",bundle)
    preflight=prepare_original_p1(bundle,events,out,a.algo_dir)
    write(out/"report.json",{"schema":SCHEMA,"status":"ADAPTER_PREPARED_ZERO_HTTP",
        "video_id":bundle["graph"]["video_id"],"story_id":bundle["graph"]["story_id"],
        "seed_basis":bundle["seed_basis"],"n_segments":len(bundle["edl"]),
        "duration_sec":bundle["duration_sec"],"n_anchor_bindings":len(bundle["anchor_bindings"]),
        "n_observation_tasks":len(bundle["observation_tasks"]),
        "annotated_nonlive_overlaps":bundle["annotated_nonlive_overlaps"],
        "input_hashes":bundle["input_hashes"],"original_p1":preflight,
        "first_live_verified":False,"release_authorized":False})

if __name__=="__main__":
    main()
