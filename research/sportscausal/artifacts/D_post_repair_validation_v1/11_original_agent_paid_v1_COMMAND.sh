#!/usr/bin/env bash
set -euo pipefail
ROOT=/data2/lpy1/worktrees/migu-sportscausal-template-gen
SC=$ROOT/research/sportscausal
PREV=$SC/artifacts/D_post_repair_validation_v1
cd "$SC"
python run_r3_original_agent.py \
  --pack "$PREV/02_long_preview/09_adapter" \
  --evidence "$PREV/01_fresh_v3r_general/04_evidence/evidence.json" \
  --events "$PREV/01_fresh_v3r_general/01_enrich/events_enriched.json" \
  --match-json "$ROOT/data/交付_out/2022-12-03 塞尔维亚vs瑞士.json" \
  --source "/mnt/data4/migu/2022-12-03 塞尔维亚vs瑞士.mp4" \
  --source-manifest "$PREV/D_source_manifest.json" \
  --original-algo "$ROOT/11.20sstory_chain/algo" \
  --out-dir "$PREV/11_original_agent_paid_v1" \
  --prepared-dir "$PREV/04_standard_v0_render_only" \
  --allow-dev \
  --enable-real-api \
  --approve-budget \
  --main-rounds 3 \
  --outer-rounds 3 \
  --max-calls 24 \
  --max-cost-usd 0.10
