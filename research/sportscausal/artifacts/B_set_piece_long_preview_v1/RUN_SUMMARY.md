# B场定位球长程故事 R3 Preview + V0（fed7389）

**结论**: 长程假设已编译为原生 R3 preview（4 个语义锚点 / 5 EDL 段）；两次破门锚点、比分绑定、`CONDITIONAL_UNVERIFIED` 保留；V0 成片可人工观看。**未**标 FIRST_LIVE_VERIFIED。

## 测试
`test_r3_long_relation_preview` + 相关回归：**OK**

## Preview 锚点
1. `tactical_attempt` team_1（选用 context 前期标注角球尝试 ~614–635s）
2. `core:3` scoring 1:1→2:1 / CONDITIONAL_UNVERIFIED
3. `core:4` scoring 2:1→2:2 / CONDITIONAL_UNVERIFIED
4. `attacking_follow_through` team_2（破门后射门跟进 ~5719–5729s）

其余 context_pool 条目保持未选用。

## Adapter / Critic（HTTP=0）
- EDL roles: tactical_attempt×2, relation_3_goal_action×1, relation_4_goal_action×1, attacking_follow_through×1（**无进球角色重复**）
- 真实 P1 request 已生成，含 `unverified_actor_hypotheses` / `hypothesis_policy`
- 原始 critic 提出的场外比分问题已排除；`native_goal_search_targets=[]`
- 记录大跨度跳切：seg2→seg3、seg3→seg4

## V0
- 成片本地：`11_v0_render/story_clean_v0.mp4`（**不入 git**；镜像 `/mnt/data4/migu/CasualStoryAgent/B_set_piece_long_preview_v1_e5e0ec0/`）
- 文本记录：`V0_RENDER_MANIFEST.json` / `v0_edl.json`（路径/sha256/时长/片段）

## 回放冲突
两处进球窗与标注 `BETWEEN_SEGMENTS` ignore 区间重叠，已写入 `REPLAY_CONFLICT_AUDIT.json`；**全部 first_live_verified=false**。
