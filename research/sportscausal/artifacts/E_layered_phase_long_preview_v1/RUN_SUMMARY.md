# E Layered Phase Long Preview v1 (`e60ea79`)

Zero-HTTP validation of isolated R3 layered-phase preview + legacy adapter over frozen discovery/evidence.

## Stage E3.0
- isolation `362e991→e60ea79`: **PASS** (only preview/adapter/tests)
- new tests: `6 passed in 0.06s`
- full pytest: `218 passed in 0.68s` (top-level `test_*.py`)
- non-`layered_phase_anchors` adapter regression vs `362e991`: **17/17 identical**

## Stage E3.1 E场 R3
- discovery recompute identical: PASS
- 6 physical EDL segments / duration **76.81s**: PASS
- goals 267/269/271 once each: PASS
- own-goal 271: actor=null, score_beneficiary=team_1, no attack inference: PASS
- 270 co-window context; causal_verified=false: PASS
- 272+273 in counter + context pool; 273 not goal/score target: PASS
- phase_switch has no physical material: PASS
- EDL windows from real atom windows; nonlive overlaps=0: PASS
- RAW/HUMAN EDL media+event sets identical: PASS
- FIRST_LIVE / quality_verified / release_authorized = false: PASS
- E3.1: **PASS**

## Stage E3.2 Adapter + P1
- Adapter preserves R3 media intervals & event sets: PASS
- Independent goal_action roles for 267/269/271; 271 tactical_role=`scoring_outcome`: PASS
- goal_targets=[]: PASS
- P1 context has phases, switch interval, 3 goal actions, counter 272/273: PASS
- a_story_template_context chars=2807 (<9000): PASS
- RAW P1 pairs=5; intervals:
  - interval_01: n_events=56 (seg:1→seg:2)
  - interval_02: n_events=32 (seg:2→seg:3)
  - interval_03: n_events=13 (seg:3→seg:4)
  - interval_04: n_events=0 (seg:4→seg:5)
  - interval_05: n_events=77 (seg:5→seg:6)
- HUMAN P1 intervals:
  - interval_01: n_events=72 (seg:1→seg:2)
  - interval_02: n_events=46 (seg:2→seg:3)
  - interval_03: n_events=13 (seg:3→seg:4)
  - interval_04: n_events=13 (seg:4→seg:5)
  - interval_05: n_events=240 (seg:5→seg:6)
- HTTP=0: PASS
- E3.2: **PASS**

## Stage E3.3 Cross-match
- `threat_phase_change:layered:1`: edl=4, dur=44.98s, adapter media/events unchanged, http=0, ctx<9000
- `threat_phase_change:layered:2`: edl=8, dur=92.64s, adapter media/events unchanged, http=0, ctx<9000
- B/C/D/FRA/CRO: no layered candidates (not forced)
- Not counted as template acceptance
- E3.3: **PASS**

**Overall: PASS**

## Stage E4 Standard V0 Render
- RAW_EVENTS_ONLY via `run_r3_original_agent.py` → original `_render_edl`
- 6 segments / 76.81s theory; MP4 77.044s aligned; goals 267/269/271 retained
- HTTP=0; FIRST_LIVE/quality/release=false
- story_clean SHA256 `7fb812a4d26333c7b9c47a17a86e97b56e26ff08c6e766863424ca86485ced85`
- Human path: `/mnt/data4/migu/CasualStoryAgent/E_layered_phase_long_preview_v1/E_RAW_layered_phase_standard_v0_story_clean.mp4`

## Stage E4 Paid Original Agent
- prepared V0 reused (`7fb812a4d26333c7b9c47a17a86e97b56e26ff08c6e766863424ca86485ced85`)
- HTTP=1, est_cost_usd=0.000973, wall=121.89s
- main rounds actual=1; revision_applied=False; no V1/V2/V3 renders
- delivery=BLOCKED; release_authorized=False

## Stage E4 Paid Original Agent (formal)
- cumulative HTTP=23/24, est_cost=$0.058565/0.10
- this_run HTTP=22, wall=1061.32s, outer=NATIVE_OUTER_COMPARISON, delivery=HUMAN_REVIEW_REQUIRED
- misconfig preserved at `04_original_agent_paid_misconfig_missing_STORY_FIRST_LLM_MODEL` (HTTP=1)

