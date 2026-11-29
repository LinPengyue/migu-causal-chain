# B场标准 V0 纠正（基于 5c94766 审计）

**策略**: 冻结 V3-R/Story Graph/EDL；`run_r3_original_agent.py` **render-only**；原始 `_render_edl` → `render_dual_delivery` → `_cut_segment(accurate_seek=True)`。零付费、未改算法、未重生 EDL、未用临时 FFmpeg 脚本。

## 调用
- 入口: `research/sportscausal/run_r3_original_agent.py`
- 命令见 `12_standard_v0_render_only_console.log`
- FFmpeg: `ffmpeg version 4.2.7-0ubuntu0.1 Copyright (c) 2000-2022 the FFmpeg developers`
- 墙钟: **73.54s**；manifest `elapsed_sec`: **66.947**
- 成片: `12_standard_v0_render_only/initial_render/story_clean.mp4`（本地/CasualStoryAgent；不入 git）
- sha256: `97ef21cc3cbb3d48f2fc3aeb3495b62a984146e280f65c4b6c61f3860509688a`
- renderer: `phase5_delivery.render_dual_delivery`；alignment.aligned=True

## 与临时 V0 实证对比（非仅凭 -ss 位置）
关键进球中段帧 vs 源中点：标准与临时均接近源（hamming 0–1）。首帧 temp≈std（0）。末帧差异较大（31）。详见 `compare_vs_temp/STANDARD_VS_TEMP_V0_AUDIT.*`。

## 冻结校验
`FREEZE_BEFORE_STANDARD_V0.json` 所列 story/EDL/临时 V0 哈希在渲染后仍全部 OK。

## 后续正式 Story Agent
必须使用已提交算法及本轮冻结的原始抽帧/Critic/Story-First/Planner/Verifier 实现（`11.20sstory_chain/algo` + `run_r3_original_agent` overlay pin）；禁止临时裁剪脚本替代 renderer。
