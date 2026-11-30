#!/usr/bin/env bash
cd /data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal
python run_fresh_v3r_general.py \
  --match-json "/data2/lpy1/worktrees/migu-sportscausal-template-gen/data/交付_out/2022-12-03 塞尔维亚vs瑞士.json" \
  --causal-atoms-json "/data2/lpy1/worktrees/migu-sportscausal-template-gen/data/交付_out/2022-12-03 塞尔维亚vs瑞士_causal.json" --allow-dev \
  --source-mp4 "/mnt/data4/migu/2022-12-03 塞尔维亚vs瑞士.mp4" \
  --expected-source-sha256 35392511902ca8913d1d491b24b30f1d579a198c659866161c3d33b18fa3b778 \
  --expected-events-sha256 cbb368db79d3d36b4ac3972f4af671b949f1f91ff337c1483c962d1ba3818cc3 \
  --expected-atom-source-sha256 7add0b5a4c50936bd12d9e865ffdda46337e45fe89f50cdbcec7cb6149a56423 \
  --score-left-team team_1 \
  --score-mapping-provenance "independently_cross_checked_annotation_internal: teams.team_1=塞尔维亚 team_2=瑞士; LIVE Goal event_000054 Related_Player=2队 notes=2队进球 then score_recognition 0:0→0:1 (right++); LIVE Goal event_000061 Related_Player=1队 notes=1队头球破门 then 0:1→1:1 (left++); therefore scoreboard left=team_1 right=team_2. Filename order not used as sole evidence." \
  --video-id "2022-12-03 塞尔维亚vs瑞士" \
  --out-dir "/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/v3r_general_D_serbia_switzerland/fresh_general_v1"
