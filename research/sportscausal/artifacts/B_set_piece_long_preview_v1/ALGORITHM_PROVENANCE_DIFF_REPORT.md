# B场 V3-R / V0 算法一致性审计（只读）

**范围**: recovery(`695b1ec`) → discovery(`f891cc0`) → long preview+V0（代码 `fed7389`，结果 `c68f187`）  
**审计产出**: `ALGORITHM_PROVENANCE_AUDIT.json`  
**约束**: 未改代码、未付费重跑、未替换算法/采样。

## 结论

1. **故事发现链路**（R2bc / R3 / long discovery / long preview / adapter）走的是 **已提交** Python 入口，运行时模块哈希与 `fed7389` 一致；Evidence / R2a.4 **未重跑**，按冻结 sha256 复用。
2. **FrameStore / story_observe / 完整 Story-First 环 / Verifier**：**本轮未调用**。Critic/Planner 仅零付费预检（`structural_diagnosis` + P1 `prepare_story_input` + `_protect_filter` fixture），`video_decoded=false`。
3. **唯一实质性视频 I/O 偏离**：V0 成片使用 **Cursor 临时内联脚本** `ffmpeg_fastseek_segment_cut_concat`（`-ss` 在 `-i` 前），**未**调用原有 `phase5_delivery.render_dual_delivery` → `_cut_segment(accurate_seek=True)` 混合 seek。这是 **视频 I/O / 预览渲染** 变更，不是故事发现算法替换；**降低了切点时间戳精度**（关键帧近似），EDL 的 `media_in/out` 字段本身未改。
4. 首次帧精确尝试（`-i` 后 `-ss`）约 5.8 分钟后中止；成功 V0 约 **31s**。

## 实际执行入口（摘要）

| 阶段 | 入口 | 分类 |
|------|------|------|
| R2bc | `r2bc_patterns.py` | 故事发现（已提交） |
| R3 | `r3_story_pipeline.py`（省略 unmatched legacy seed） | 故事发现（已提交） |
| 长程发现 | `relation_narrative_discovery.py` | 故事发现（已提交） |
| 长程预览 | `r3_long_relation_preview.py` | 故事发现（已提交） |
| Adapter | `r3_legacy_agent_adapter.py` + staged algo | 冻结适配器路径 |
| Critic 预检 | `r3_critic_preflight.py` + staged critic/P1 | 冻结离线路径 |
| V0 渲染 | **未提交** inline ffmpeg | 临时实验脚本 / 视频 I/O |

Staged algo 根: `artifacts/e2e_five_template_prep_v1/overlay/algo`（其中 `frames.py` / `video_renderer.py` / `phase5_delivery.py` 与 `11.20sstory_chain` **字节一致**）。

## ffmpeg_fastseek vs 原 renderer

| | 原有 `_cut_segment` | 本轮 V0 |
|--|---------------------|---------|
| seek | hybrid：粗 `-ss` 在 `-i` 前 + 细 `-ss` 在 `-i` 后 | 仅 `-ss` 在 `-i` 前 |
| 归一化/叠加 | scale/fps/overlay，双路 clean+qc | 无；单路 concat copy |
| 入口 | `_render_edl` → `render_dual_delivery` | Cursor 临时脚本 |
| 精度 | 设计为 accurate_seek | keyframe-approx，**精度下降** |

## 变更三分法

- **故事发现算法修改（已提交）**: conditional corner / long discovery / long preview / native goal roles（`90cf5b9`…`fed7389`）
- **视频 I/O 实现修改（未入库）**: V0 fastseek 内联 ffmpeg
- **临时实验脚本**: 哈希记录、断言 dump、REPLAY 审计、CasualStoryAgent 拷贝

详细哈希与命令见同目录 `ALGORITHM_PROVENANCE_AUDIT.json`。
