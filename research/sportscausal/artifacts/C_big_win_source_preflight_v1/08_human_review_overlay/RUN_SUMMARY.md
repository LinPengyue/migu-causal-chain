# G1 human source review overlay (C / Levante–Rayo)

Zero-HTTP regression on `27662dc`.

## Correction
- Derived copy only: `atom_fill_0014_Goal_1411009` notes → `越位在先，进球取消（人工源视频核验）`
- Times, windows, score path, and other events unchanged

## Rebuild
- Reused frozen `predicted_causal` + `score_path` (no strip re-run)
- Rebuilt Evidence → R1 → R2a.4 under this overlay directory

## Results
- 3 score-bound goals unchanged vs freeze (`1281.935` / `2080.78` / `5690.415`)
- `1411.009s` → `goal_kind=cancelled`, `score_binding=null`, not in scoring outcomes
- Three valid-goal executors remain `UNRESOLVED`
- `input_tier=HUMAN_ATOM_ENRICHED_DEV`; `automatic_first_live_verified=false`

## Tests
- `test_apply_human_event_review.py`: 7 passed
- top-level pytest (`--ignore=artifacts`): 257 passed
