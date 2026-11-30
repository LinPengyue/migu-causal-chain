#!/usr/bin/env bash
cd /data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal
python run_fresh_v3r_general.py \
  --match-json "/data2/lpy1/worktrees/migu-sportscausal-template-gen/data/交付_out/2022-12-03 塞尔维亚vs瑞士.json" \
  --causal-atoms-json "/data2/lpy1/worktrees/migu-sportscausal-template-gen/data/交付_out/2022-12-03 塞尔维亚vs瑞士_causal.json" --allow-dev \
  --source-mp4 "/mnt/data4/migu/2022-12-03 塞尔维亚vs瑞士.mp4" \
  --expected-source-sha256 35392511902ca8913d1d491b24b30f1d579a198c659866161c3d33b18fa3b778 \
  --expected-events-sha256 4a164fc70b076eacc3a5345ae156ac659a3447160393d743e831f2980b62787e \
  --expected-atom-source-sha256 a7381595c4e7d78725e86d3da197200b1e09bbb07f22beb86b2e9f2c641d8c2e \
  --score-left-team team_1 \
  --score-mapping-provenance "independently_cross_checked_annotation_internal: teams.team_1=塞尔维亚 team_2=瑞士; LIVE goals event_000054(2队/right 0:0→0:1), event_000061(1队/left 0:1→1:1), event_000109(1队/left→2:1), event_000110(2队/right→2:2), event_000111(2队/right→2:3); left=team_1 right=team_2. Filename order not sole evidence." \
  --video-id "2022-12-03 塞尔维亚vs瑞士" \
  --out-dir "/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/D_post_repair_validation_v1/01_fresh_v3r_general"
