# pytest_late_winner
python -m pytest test_late_winner_discovery.py -q

# pytest_toplevel
python -m pytest -q --ignore=artifacts

# without_clock
python late_winner_discovery.py --evidence artifacts/stage1_2_evidence_preflight_20261125/A_uae_oman/keeper_rescue/evidence.json --graph artifacts/v3r_general_r2a4_preflight/A/relation_graph.json --episodes artifacts/v3r_general_r2a4_preflight/A/causal_episodes.json --score artifacts/v3r_general_r2a3_preflight/inputs_prepared/A_score_path_from_t01.json --out-dir artifacts/A_late_winner_source_preflight_v1/02_without_clock

# public_clock_dev
python late_winner_discovery.py --evidence artifacts/stage1_2_evidence_preflight_20261125/A_uae_oman/keeper_rescue/evidence.json --graph artifacts/v3r_general_r2a4_preflight/A/relation_graph.json --episodes artifacts/v3r_general_r2a4_preflight/A/causal_episodes.json --score artifacts/v3r_general_r2a3_preflight/inputs_prepared/A_score_path_from_t01.json --clock-witness artifacts/A_late_winner_source_preflight_v1/01_PUBLIC_CLOCK_DEV.json --allow-dev --out-dir artifacts/A_late_winner_source_preflight_v1/03_public_clock_dev

# clock_without_allow_dev
python late_winner_discovery.py --evidence artifacts/stage1_2_evidence_preflight_20261125/A_uae_oman/keeper_rescue/evidence.json --graph artifacts/v3r_general_r2a4_preflight/A/relation_graph.json --episodes artifacts/v3r_general_r2a4_preflight/A/causal_episodes.json --score artifacts/v3r_general_r2a3_preflight/inputs_prepared/A_score_path_from_t01.json --clock-witness artifacts/A_late_winner_source_preflight_v1/01_PUBLIC_CLOCK_DEV.json --out-dir artifacts/A_late_winner_source_preflight_v1/04_clock_without_allow_dev
