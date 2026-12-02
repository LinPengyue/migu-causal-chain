# Late Winner H2 zero-paid long preview + adapter

Head: `a9b0296` vs base `637aa9d` (3 files). Dual branches identical.

## H2.0
- pytest: 9 + 291 passed
- 9-template adapter before/after fingerprints identical (incl. Big Win)

## H2.1 A-field
- `ANCHOR_PREVIEW_READY`
- goals: atom_fill_0004 / 0075 / 0104; decisive=0104; FT=event_000749 (2:1)
- stages: earlier_development=6, decisive_leadup=3, after_decisive=2

## H2.2 Adapter/P1
- `ADAPTER_PREPARED_ZERO_HTTP`, seed=r3
- decisive_late_winner_goal_action once; build-up as late_winner_goal_build_up_context
- context 4601 < 9000; annotated_nonlive_overlaps=[]

## H2.3
- No fabricated clocks. Cross-match without clock: all safe reject / NO_CANDIDATE.
- Synthetic unit tests pass separately; A READY only with PUBLIC_CLOCK_DEV+allow-dev.

HTTP=0; no render; no Story Agent.
