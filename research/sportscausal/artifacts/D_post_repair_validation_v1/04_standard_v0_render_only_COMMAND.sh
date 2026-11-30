#!/usr/bin/env bash
cd /data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal
ART=artifacts/D_post_repair_validation_v1
python run_r3_original_agent.py \
  --pack "$ART/02_long_preview/09_adapter" \
  --evidence "$ART/01_fresh_v3r_general/04_evidence/evidence.json" \
  --events "$ART/01_fresh_v3r_general/01_enrich/events_enriched.json" \
  --match-json "/data2/lpy1/worktrees/migu-sportscausal-template-gen/data/交付_out/2022-12-03 塞尔维亚vs瑞士.json" \
  --source "/mnt/data4/migu/2022-12-03 塞尔维亚vs瑞士.mp4" \
  --source-manifest "$ART/D_source_manifest.json" \
  --original-algo "/data2/lpy1/worktrees/migu-sportscausal-template-gen/11.20sstory_chain/algo" \
  --out-dir "$ART/04_standard_v0_render_only" \
  --allow-dev
