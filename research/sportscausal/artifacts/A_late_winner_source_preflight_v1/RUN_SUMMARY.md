# Late Winner H0/H1 zero-paid validation

Head: `36e07e5` (4 files vs `f58aadb`). Dual branches identical.

## Tests
- `test_late_winner_discovery.py`: 14 passed
- top-level pytest (`--ignore=artifacts`): 282 passed

## A-field discovery
1. Without clock → `NOT_READY` / `missing_action_clock`
2. Public clock + `--allow-dev` → `CANDIDATE_READY`, winner=`team_1`, path=3, goal=`atom_fill_0104_Goal_6843088`, 1:1→2:1
3. Public clock without `--allow-dev` → `NOT_READY` / `external_clock_dev_only`

HTTP=0; no render; no Story Agent.
