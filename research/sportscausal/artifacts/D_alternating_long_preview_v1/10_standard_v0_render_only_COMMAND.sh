#!/usr/bin/env bash
cd /data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal
PREV=artifacts/D_alternating_long_preview_v1
python run_r3_original_agent.py \
  --pack "$PREV/09_adapter" \
  --evidence "artifacts/D_alternating_threats_semantic_repair_v1/rerun_from_frozen_evidence/D/00_frozen_inputs/evidence.json" \
  --events "artifacts/v3r_general_D_serbia_switzerland/fresh_general_v1/01_enrich/events_enriched.json" \
  --match-json "/data2/lpy1/worktrees/migu-sportscausal-template-gen/data/交付_out/2022-12-03 塞尔维亚vs瑞士.json" \
  --source "/mnt/data4/migu/2022-12-03 塞尔维亚vs瑞士.mp4" \
  --source-manifest "$PREV/D_source_manifest.json" \
  --original-algo "/data2/lpy1/worktrees/migu-sportscausal-template-gen/11.20sstory_chain/algo" \
  --out-dir "$PREV/10_standard_v0_render_only" \
  --allow-dev
