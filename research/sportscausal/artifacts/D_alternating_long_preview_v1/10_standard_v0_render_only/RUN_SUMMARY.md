# D场交替威胁长程故事 — 标准 V0 渲染（render-only）

- git parent: `81c0ad1`
- pack: frozen `09_adapter`（未重跑 V3-R / Discovery / R3 / Adapter）
- HTTP=0，无付费 API，无 Story Agent
- renderer: `phase5_delivery.render_dual_delivery`（`accurate_seek=True`）
- EDL: **10** 段，理论时长 **100.33s**，边界未改（`windows_unchanged_vs_pack=true`）
- 实际 MP4: **100.705s**（alignment delta 0.375s ≤ 2s）

## 标准 V0
- 路径: `10_standard_v0_render_only/initial_render/story_clean.mp4`
- SHA256: `55be61df4412e962b58418e1a3b20a1752f3d61ebbafff62c35c5e62cee0aa10`
- plan SHA256: `cc892d001b6653c6765ee4b094411384cc47cb66439ce617279bf6da03fb0626`
- EDL SHA256: `5da694660e06a51f68a6175d9c037cda463a59d4212457e6c4a9b2cebf549b35`
- 墙钟 `/usr/bin/time`: **161.77s**（含源视频 SHA）
- `render_manifest.elapsed_sec`: **153.261s**

CasualStoryAgent: `/mnt/data4/migu/CasualStoryAgent/D_alternating_long_preview_v1/`
