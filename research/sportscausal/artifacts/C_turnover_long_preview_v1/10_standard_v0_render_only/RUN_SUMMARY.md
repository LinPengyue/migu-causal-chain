# C场攻守转换长程故事 — 标准 V0 渲染（render-only）

- git parent: `66a3778`
- pack: frozen `09_adapter`（未重跑 V3-R / Discovery / R3 / Adapter）
- HTTP=0，无付费 API，无 Story Agent
- renderer: `phase5_delivery.render_dual_delivery`（`accurate_seek=True`）
- EDL: 5 段，理论时长 **53.390s**，边界未改
- 实际 MP4: **53.592s**（alignment delta 0.202s ≤ 2s）

## 标准 V0
- 路径: `10_standard_v0_render_only/initial_render/story_clean.mp4`
- SHA256: `b23ae2c59e89fec9cb71635b47db5e6cf850991f1f90f8885a733af4a02f8525`
- 墙钟 `/usr/bin/time`: **146.56s**（含源视频二次 SHA）
- `render_manifest.elapsed_sec`: **139.375s**

## 人工对照（不入 EDL / 不替换 V0）
- 源连续窗 `[5672.650, 5697.460]`
- `human_only/core_continuous_human_only.mp4`
- SHA256: `d1eafa4ebc7118b3b2c4029727682671bcf1df430539158cfd6192aa560f3d12`
- ffprobe: **24.834s**
- `/usr/bin/time`: **54.31s**

CasualStoryAgent: `/mnt/data4/migu/CasualStoryAgent/C_turnover_long_preview_v1/`
