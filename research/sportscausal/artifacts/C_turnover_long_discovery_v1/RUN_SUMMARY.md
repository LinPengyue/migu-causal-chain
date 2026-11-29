# C场攻守转换 Single-Core Narrative Discovery

- git: `eb77c7997dafd7864130db6610ff76c736cb2144`
- pytest: **2 failed, 53 passed**（夹具 `run(...turnover)` 产出 0 条 local；**未改算法**）
- HTTP=0, API Cost=0, no FanEdit / EDL / render / paid API
- C discovery checks: 24 pass / 0 fail

## C 真实数据
- candidate: `turnover_to_goal:1:expanded` status=`SINGLE_CORE_NARRATIVE_HYPOTHESIS_UNVERIFIED`
- core path: `['atom_fill_0094_Defensive_action_5683594', 'atom_fill_0095_Assist_5686329', 'atom_fill_0096_Goal_5690415']`
- subjects: ['team_2']
- hypothesis preserved from local: actor=`team_2` action=`ball_recovery` support=`['pred_0057']`
- score_phase_bounds: {'before_start_sec': 2082.78, 'after_end_sec': 7764.074, 'previous_boundary': 'bound_goal', 'next_boundary': 'source_end'}
- context_pool n=90 kinds={'observed_recovery': 40, 'attacking_delivery': 16, 'attacking_attempt': 3, 'observed_defensive_response': 19, 'observed_possession': 8, 'goalkeeper_rescue': 1, 'same_core_support_chain_only': 5} regions={'before_core': 52, 'after_core': 38}
- all selected=false: True
- issue_rows: 0

### 上下文摘要
- before recovery/defense: 28
- before threat/attack/possession: 18
- after-core responses: 38
- same-core-chain context: 8

## Cross-match（功能行为，非正例验收）
- **A**: {'label': 'A', 'local_path': '/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/C_turnover_recovery_v1/cross_match/A_turnover_to_goal_new.json', 'n_local': 1, 'status': 'OK', 'n_expanded': 1, 'http_calls': 0, 'candidate_ids': ['turnover_to_goal:1:expanded'], 'all_unselected': True, 'pool_sizes': [50], 'bounds': [{'before_start_sec': 6451.644, 'after_end_sec': 8149.48, 'previous_boundary': 'bound_goal', 'next_boundary': 'source_end'}], 'core_paths': [['event_000668', 'event_000669', 'atom_fill_0100_Pass_6829010', 'atom_fill_0101_Win_an_aerial_duel_6831837', 'atom_fill_0102_Assist_6836608', 'atom_fill_0103_Shot_6841456', 'atom_fill_0104_Goal_6843088']]}
- **B**: {'label': 'B', 'local_path': '/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/C_turnover_recovery_v1/cross_match/B_turnover_to_goal_new.json', 'n_local': 1, 'status': 'OK', 'n_expanded': 1, 'http_calls': 0, 'candidate_ids': ['turnover_to_goal:1:expanded'], 'all_unselected': True, 'pool_sizes': [224], 'bounds': [{'before_start_sec': 0, 'after_end_sec': None, 'previous_boundary': 'source_start', 'next_boundary': 'unresolved'}], 'core_paths': [['atom_fill_0034_Defensive_action_1970563', 'atom_fill_0035_Assist_1973489', 'atom_fill_0036_Shot_1977587', 'atom_fill_0037_Goal_1979427']]}
- **FRA**: {'label': 'FRA', 'local_path': '/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/C_turnover_recovery_v1/cross_match/FRA_turnover_to_goal_new.json', 'n_local': 1, 'status': 'OK', 'n_expanded': 1, 'http_calls': 0, 'candidate_ids': ['turnover_to_goal:1:expanded'], 'all_unselected': True, 'pool_sizes': [108], 'bounds': [{'before_start_sec': 2412.091, 'after_end_sec': 5434.743, 'previous_boundary': 'bound_goal', 'next_boundary': 'bound_goal'}], 'core_paths': [['atom_fill_0032_Defensive_action_2722043', 'atom_fill_0033_Assist_2723661', 'atom_fill_0034_Pass_2724317', 'atom_fill_0035_Shot_2725100', 'atom_fill_0036_Goal_2726188']]}

## Failed checks / pytest
- discovery audit fails: none
- pytest: see pytest.log (2 failed on fixture expecting local turnover candidate)
