# Stage 0.2 Cross-template Adapter Regression

- before: `101471f`
- after: `c44c1b3`
- blocking_all_pass: **True**

## A_comeback (comeback)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_keeper_rescue (keeper_rescue)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_alternating_cross (alternating_threats)
- status: `PASS_ALTERNATING`
- blocking: True
- semantic_diffs: 3

## B_set_piece_long (set_piece_breakthrough)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## C_turnover (turnover_to_goal)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## D_post_repair_alternating (alternating_threats)
- status: `PASS`
- blocking: True
- semantic_diffs: 135
- d_acceptance: `{"n_goal_actions": 5, "goal_action_event_ids": ["event_000054", "event_000061", "event_000109", "event_000110", "event_000111"], "n_edl_segments": 9, "duration_sec": 91.24000000000012, "media_windows_equal": true, "event_sets_equal": true, "story_nodes_order_equal": true, "attacking_threat_tactical_on_goals": true, "roles_keep_attacking_threat_or_goal_action": true, "no_first_live_uplift": true, "goal_actions_first_live_false": true, "release_authorized_false": true, "first_live_verified_top_false": true}`

## D_old_alternating_preview (alternating_threats)
- status: `INVARIANT_REJECT_SUPERSEDED`
- blocking: False
- semantic_diffs: None
- after_error: ValueError: multiple distinct goal annotations in one threat row
- source: research/sportscausal/r3_legacy_agent_adapter.py:220

## validation_B_set_piece_long (set_piece_breakthrough)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## D_post_eq1 (equalization)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## D_post_lead (lead_preservation)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## D_post_keeper1 (keeper_rescue)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## D_post_comeback (comeback)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## D_post_threat_phase1 (threat_phase_change)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_equalization (equalization)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_lead (lead_preservation)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_turnover (turnover_to_goal)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_threat_phase (threat_phase_change)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

## A_alt_score_context (alternating_threats_score_context)
- status: `PASS`
- blocking: True
- semantic_diffs: 0

