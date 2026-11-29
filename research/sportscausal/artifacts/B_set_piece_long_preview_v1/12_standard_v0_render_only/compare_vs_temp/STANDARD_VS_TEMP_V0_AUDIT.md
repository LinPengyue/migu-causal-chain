# Standard V0 vs Temp V0 差异审计

- 标准渲染耗时: **66.947s**（`/usr/bin/time` 墙钟 **73.54s**）
- 临时 V0 耗时: **~30.8s**（先前 fastseek）
- 标准 sha256: `97ef21cc3cbb3d48f2fc3aeb3495b62a984146e280f65c4b6c61f3860509688a`
- 临时 sha256: `992dcf8e1864aefa8e7031a5da218e7d607ae50e4f0315b50effbd9e5e020214`
- 入口: `run_r3_original_agent.py` render-only → `_render_edl` → `render_dual_delivery` → `_cut_segment(accurate_seek=True)`
- FFmpeg: `ffmpeg version 4.2.7-0ubuntu0.1 Copyright (c) 2000-2022 the FFmpeg developers`

## 帧对比（16×16 avg-hash Hamming；越小越像）

- `first_frame`: hamming=0 identical_jpg=False
- `last_frame`: hamming=31 identical_jpg=False
- `seg1_mid_temp_vs_std`: hamming=0 identical_jpg=False
- `seg1_mid_std_vs_source`: hamming=55 identical_jpg=False
- `seg1_mid_temp_vs_source`: hamming=55 identical_jpg=False
- `seg:3_mid_temp_vs_std`: hamming=1 identical_jpg=False
- `seg:3_mid_std_vs_src_mid`: hamming=0 identical_jpg=False
- `seg:3_mid_temp_vs_src_mid`: hamming=1 identical_jpg=False
- `seg:3_mid_std_vs_src_in`: hamming=23 identical_jpg=False
- `seg:3_mid_temp_vs_src_in`: hamming=24 identical_jpg=False
- `seg:4_mid_temp_vs_std`: hamming=0 identical_jpg=False
- `seg:4_mid_std_vs_src_mid`: hamming=0 identical_jpg=False
- `seg:4_mid_temp_vs_src_mid`: hamming=0 identical_jpg=False
- `seg:4_mid_std_vs_src_in`: hamming=13 identical_jpg=False
- `seg:4_mid_temp_vs_src_in`: hamming=13 identical_jpg=False

## 冻结产物未变

- story_graph: OK
- initial_edl_r3: OK
- adapter_story_plan: OK
- adapter_candidate_edl: OK
- adapter_report: OK
- temp_v0_mp4: OK
- temp_v0_manifest: OK
- temp_v0_edl: OK
- provenance_audit: OK
