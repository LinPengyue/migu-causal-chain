# B场标准V0 无渲染视觉观察对照（d36492f）

**范围声明**: 仅验证观察原语（native `story_observe` 采样请求 → `story_time_to_media` + 原 `FrameStore` 抽源帧）。**不是**完整无渲染 Story Agent，也**不是**正式 Benchmark 效率结果。

## 运行
- 代码: `d36492f` / `audit_virtual_story_observation.py`
- 冻结 pack: `09_adapter`；标准成片: `12_standard_v0_render_only`（renderer=`phase5_delivery.render_dual_delivery`）
- 测试: `test_audit_virtual_story_observation` + 相关回归 **OK**
- 冻结校验: adapter EDL/plan、story_graph、标准 V0 sha **未变**

## 耗时（RUNTIME_PROFILE）
| 项 | 秒 |
|----|----|
| 原始 Observe（全层） | 10.633041 |
| 虚拟 Global 抽帧 | 4.338985 |
| 虚拟 Paragraph 抽帧 | 6.869379 |
| 标准 V0 渲染（历史 manifest） | 66.947 |
| 审计总墙钟（含哈希/诊断） | 62.018173 |

预算: global used 12/16；paragraph 18/24；cache hits=0。

## 对照结果
- Global+Paragraph 对比帧: **30**；全部 `MAPPED`；`source_pts_outside_window=0`；`nominal_segment_changed=0`
- 解码 PTS−请求: abs mean **0.008733s**（max 0.017）
- 图像 256×144 RGB MAE: mean **10.24015**（min 1.75581, max 33.33297）；exact JPEG match=0（预期：成片再编码 vs 源直抽）
- Local 层 9 帧未做源重映射（脚本仅对照 global/paragraph）

## 重点：切缝 / 两次定位球破门 / 尾部
详见 `DIFF_ANALYSIS.json` → `focus_boundary_goals_tail`。要点：
- 两次 goal（seg:3 / seg:4）均映射到正确源窗，PTS 在窗内
- 切缝附近采样未出现 segment 错绑（`nominal_segment_changed=0`）
- 成片尾部（story≈39.441）映射到 seg:5 源尾，PTS 在窗内；MAE≈10.65（再编码差异，非错段）

## 非宣称
`equivalence_established=false`；`quality_verified=false`；`first_live_verified=false`；`http_calls=0`；`rendered_new_video=false`。
