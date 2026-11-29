# B场 set_piece_breakthrough 长程故事发现（281efeb）

**结论**: 两个局部定位球破门单元可组成 1 条 `LONG_NARRATIVE_HYPOTHESIS_UNVERIFIED`（共同 `Corner_kick` 母题 + 连续比分转移 1:1→2:1→2:2）。`context_pool` 共 19 项，**全部 `selected=false`**。≠ ST-089 10 段完整成片识别。

## 测试
`test_relation_narrative_discovery` + R2bc/R3/adapter/R2a4/R1 回归：**OK**

## 冻结输入（695b1ec）
Evidence / R2a.4 relation_graph 与 695b1ec recovery 哈希一致；local=`B_set_piece_recovery_v1/07_r2bc/set_piece_breakthrough.json`。695b1ec 产物保留未改。

## 长程候选 `set_piece_breakthrough:long:1`
| Core | 主体 | 路径 | 比分 |
|------|------|------|------|
| :1 | team_1 奥萨苏纳 | Corner→Shot→Goal @3130.93–3133.97 | 1:1→2:1 |
| :2 | team_2 塞尔塔 | Corner→Shot→Goal @5655.42–5657.62 | 2:1→2:2 |

关系: `recurring_tactical_motif_in_score_sequence`（causal_verified=false）

## context_pool 分区（未选用）
- **before_first_core (10)**: 2×前期定位球尝试（~618s 有标注；~2240s fill+扑救）+ 8×第一次破门前组织（pred_0030）
- **between_or_near_cores (5)**: 第二次破门前组织（pred_0053，含对方任意球共现）
- **after_last_core (4)**: 第二次破门后攻防回应（解围/射门被挡/再角球/争顶）

## ST-089 离线差距
- 缺：第一次破门后回应；两球之间长空窗；10 段成片化/包装镜头
- 可能冗余：pred_0053 中对方任意球共现、弱标注 fill 尝试、窗口碎片化
- 未用金标拼 EDL / 未自动选材

详见 `CONTEXT_POOL_INVENTORY.json`、`ST089_OFFLINE_GAP.json`。
