# Stage 0 Cross-template Isolation Verdict

- commits: `101471f` → `c44c1b3`
- Stage 0.1 isolation: **PASS**
- Stage 0.2 adapter regression (blocking): **PASS** (17 blocking / 18 total)
- Stage 0.3 pytest: **PASS** (`202 passed in 0.65s`)
- **Overall: PASS — proceed Stages 1–5**

## D post-repair acceptance
```json
{
  "n_goal_actions": 5,
  "goal_action_event_ids": [
    "event_000054",
    "event_000061",
    "event_000109",
    "event_000110",
    "event_000111"
  ],
  "n_edl_segments": 9,
  "duration_sec": 91.24000000000012,
  "media_windows_equal": true,
  "event_sets_equal": true,
  "story_nodes_order_equal": true,
  "attacking_threat_tactical_on_goals": true,
  "roles_keep_attacking_threat_or_goal_action": true,
  "no_first_live_uplift": true,
  "goal_actions_first_live_false": true,
  "release_authorized_false": true,
  "first_live_verified_top_false": true
}
```

## Notes
- Non-alternating templates: semantic adapter output identical.
- A alternating: structural media/events/nodes stable; role metadata may differ.
- Pre-repair D long pack rejects under new multi-goal-per-threat invariant (`r3_legacy_agent_adapter.py:220`); superseded by post-repair D.

