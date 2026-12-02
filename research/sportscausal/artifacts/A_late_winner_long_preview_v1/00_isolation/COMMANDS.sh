# H2.0
python -m pytest test_r3_late_winner_preview.py -q
python -m pytest -q --ignore=artifacts

# H2.1
python r3_late_winner_preview.py \
  --result artifacts/A_late_winner_source_preflight_v1/03_public_clock_dev/discovery.json \
  --evidence artifacts/stage1_2_evidence_preflight_20261125/A_uae_oman/keeper_rescue/evidence.json \
  --graph artifacts/v3r_general_r2a4_preflight/A/relation_graph.json \
  --episodes artifacts/v3r_general_r2a4_preflight/A/causal_episodes.json \
  --score artifacts/v3r_general_r2a3_preflight/inputs_prepared/A_score_path_from_t01.json \
  --allow-dev \
  --out-dir artifacts/A_late_winner_long_preview_v1/01_A_field/r3

# H2.2
python r3_legacy_agent_adapter.py \
  --story-dir artifacts/A_late_winner_long_preview_v1/01_A_field/r3 \
  --evidence artifacts/stage1_2_evidence_preflight_20261125/A_uae_oman/keeper_rescue/evidence.json \
  --events /data2/lpy1/_story_va_outputs/v3/plan2/full_e2e_A_strict_lin_20261108_095704/01_to_04_fresh_v3r/01_enrich/events_enriched.json \
  --algo-dir /data2/lpy1/worktrees/migu-sportscausal-template-gen/11.20sstory_chain/algo \
  --seed r3 --allow-dev \
  --out-dir artifacts/A_late_winner_long_preview_v1/02_adapter_p1
