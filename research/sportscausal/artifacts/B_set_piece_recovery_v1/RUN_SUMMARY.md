# B场 set_piece_breakthrough 局部候选恢复（461dbf7）

**结论**: R2bc 恢复 **2** 个局部定位球破门候选；角球主体为 `CONDITIONAL_UNVERIFIED`。冻结 Evidence/R2a.4 未改。**不等于** FanEdit ST-089 完整长程故事识别成功。

## 单元测试
132 tests OK（R1/R2a/R2bc/R3/adapter/critic/agent 相关）

## 候选

### set_piece_breakthrough:1（team_1 / 奥萨苏纳）
- 路径: `atom_fill_0070_Corner_kick_3130930` → `atom_fill_0071_Shot_3132270` → `atom_fill_0072_Goal_3133968`
- 短链: `pred_0030` (`corner_coop_goal`)
- 假设: CONDITIONAL_UNVERIFIED / team_1
- 观察任务: `observe:r2bc:set_piece_breakthrough:1`（首问：独立识别实际开角球方）
- 初始EDL: 1 段，3130.93–3135.968s

### set_piece_breakthrough:2（team_2 / 塞尔塔）
- 路径: `atom_fill_0114_Corner_kick_5655418` → `atom_fill_0115_Shot_5657158` → `atom_fill_0116_Goal_5657621`
- 短链: `pred_0053`, `pred_0054`
- 假设: CONDITIONAL_UNVERIFIED / team_2
- 观察任务: `observe:r2bc:set_piece_breakthrough:2`
- 初始EDL: 1 段，5655.418–5659.621s

## 不变性
Evidence / relation_graph / causal_episodes / semantics / score sha256 与运行前一致；fill 角球仍无 `set_piece_execution` 谓词；进球 `goal_executor=null`；比分绑定仍来自冻结 graph。

## Agent 预检（零付费）
- Adapter: `ADAPTER_PREPARED_ZERO_HTTP`
- Critic: http=0；因单段 EDL，`n_p1_pairs=0`（无固定 P1 request 文件）
- 但 `a_story_template_context` 含 `unverified_actor_hypotheses` + `hypothesis_policy`（要求独立核验，不得把假设当已观测执行）

## ST-089 差距（离线对照，未用于拼 EDL）
- 参考故事 10 段 vs 本轮局部 1 段/~4–5s 终点微路径
- 预测 `corner_coop_goal` 链 PARTIAL 且含更长前序成员；relation_path 有意不把整窗拼进故事
- **局部候选恢复 ≠ ST-089 成功**

## 产物目录
`artifacts/B_set_piece_recovery_v1/`
