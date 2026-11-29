# C场攻守转换核心路径恢复验证

- git: `203bb205f8dc913c2fd703e34cce6e6a58848366`
- pytest: **91 passed** (`pytest.log`)
- HTTP=0, API Cost=0, no Story Agent / render / FanEdit / algo edit
- checks: **51 pass / 1 fail**

## C R2bc-only（相对 frozen fresh_general_v1）
- turnover: 0 → **1**
- recovered: `turnover_to_goal:1`
- path: `['atom_fill_0094_Defensive_action_5683594', 'atom_fill_0095_Assist_5686329', 'atom_fill_0096_Goal_5690415']`
- subjects: ['team_2']
- action/actor hypothesis: `ball_recovery` / `team_2` status=`CONDITIONAL_UNVERIFIED`
- support_chain_ids: ['pred_0057']
- score: 0:2 → 0:3
- pred_0060 excluded from path/support: yes
- Evidence/R2a.4 graph unmodified: yes
- R2bc obs task `observe:r2bc:turnover_to_goal:1` questions: ['independently verify whether the defensive action actually recovers possession, which team executes it, and whether that possession leads to the goal; reject the hypothesis if contradicted', 'verify continuity and actual action roles', 'verify tactical or turnover-to-goal relationship', 'confirm first live footage']

## Cross-match turnover deltas
- **A**: old=['turnover_to_goal:1'] new=['turnover_to_goal:1'] added=[] removed=[] changed=[] suspicious_no_defensive=[] other_changed=[]
- **B**: old=[] new=['turnover_to_goal:1'] added=['turnover_to_goal:1'] removed=[] changed=[] suspicious_no_defensive=[] other_changed=[{'tid': 'set_piece_breakthrough', 'vs': 'historical_r2bc_preflight', 'detail': {'old_ids': [], 'new_ids': ['set_piece_breakthrough:1', 'set_piece_breakthrough:2'], 'matches_B_set_piece_recovery_v1': True}}]
- **C**: old=[] new=['turnover_to_goal:1'] added=['turnover_to_goal:1'] removed=[] changed=[] suspicious_no_defensive=[] other_changed=[]
- **FRA**: old=[] new=['turnover_to_goal:1'] added=['turnover_to_goal:1'] removed=[] changed=[] suspicious_no_defensive=[] other_changed=[]
- **CRO**: old=[] new=[] added=[] removed=[] changed=[] suspicious_no_defensive=[] other_changed=[]

## Notes
- FRA/B/C added turnover candidates are CONDITIONAL_UNVERIFIED with Defensive_action in path; not treated as verified quality gains.
- B `set_piece_breakthrough` vs historical `v3r_general_r2bc_preflight/B` (0→2) matches prior `B_set_piece_recovery_v1`; flagged as baseline delta.

## Failed checks
- `cross.B.other_vs_historical_preflight::set_piece_breakthrough`: {"old_ids": [], "new_ids": ["set_piece_breakthrough:1", "set_piece_breakthrough:2"], "matches_B_set_piece_recovery_v1": true}

## ERRATA
- 报告笔误已纠正：C主体假设为 **team_2**，支持短链为 **pred_0057**（以 `turnover_to_goal_new.json` / INTEGRATION_AUDIT 为准；原始 JSON 未改）。
