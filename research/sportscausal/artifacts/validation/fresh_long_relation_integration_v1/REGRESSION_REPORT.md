# Fresh long-relation integration validation

- git: `b0b82f70f0efd77a898da8759e7360e1c14d88ca` (expected `b0b82f7…`)
- pytest: see `pytest.log`
- HTTP=0, API Cost=0, video_render=false
- checks: 42 pass / 0 fail

## B frozen regression
- R2bc local set_piece: ['set_piece_breakthrough:1', 'set_piece_breakthrough:2']
- long id: `set_piece_breakthrough:long:1`
- discovery == frozen: True
- EDL == frozen preview: True (segments=5, duration=39.441, semantic_anchors=4)
- adapter roles match: True
- P1 intervals match: True
- local R2bc/disk unmodified: true required
- non-set_piece in recovery pack unchanged: ['alternating_threats_score_context:1', 'keeper_rescue:1']

## A/B/C compatibility
- **A_compat**: set_piece_before={} discovery_n=None mode=frozen_inventory_only
- **B_compat**: set_piece_before={} discovery_n=None mode=frozen_inventory_only
- **C_fresh**: set_piece_before={} discovery_n=0 mode=integrated
- **FRA_fresh**: set_piece_before={'set_piece_breakthrough:1': {'story_id': 'set_piece_breakthrough:1', 'template_id': 'set_piece_breakthrough', 'operator': 'relation_path', 'subjects': ['team_1'], 'event_member_ids': ['atom_fill_0015_Pass_2405195', 'atom_fill_0016_Assist_2407334', 'atom_fill_0017_Pass_2407522', 'atom_fill_0018_Shot_2409235', 'atom_fill_0019_Goal_2410091', 'event_000080', 'event_000081'], 'edl_sha256': '8d4d83ef7f27b84b8f6f949d82ce530ad8862993258f339eb3b36212e776d609', 'graph_sha256': 'e335f9c9f429c74ce387b6fc936cb2181cf44d31a3567ea9112ad6a335313ddc', 'legacy_seed': {'status': 'not_applicable'}, 'n_segments': 3, 'duration_sec': 16.667}, 'set_piece_breakthrough:2': {'story_id': 'set_piece_breakthrough:2', 'template_id': 'set_piece_breakthrough', 'operator': 'relation_path', 'subjects': ['team_1'], 'event_member_ids': ['atom_fill_0065_Shot_5661612', 'atom_fill_0066_Goal_5662164', 'event_000262', 'event_000263'], 'edl_sha256': '8582894652939e29502f96aa3c208e42753c97c5a3242acd021cc608d5903e82', 'graph_sha256': '3620b1806e1d84df179ed181bd711731802323f7cf2559fb39b5a06e75f20812', 'legacy_seed': {'status': 'not_applicable'}, 'n_segments': 3, 'duration_sec': 22.592}} discovery_n=0 mode=integrated
- **CRO_fresh**: set_piece_before={} discovery_n=0 mode=integrated

## Failed checks
- none

## Actual differences
- B discovery / Initial EDL / Adapter roles / P1 intervals / event members: **no diff** vs frozen long preview & discovery.
- FRA: R2bc has 2 local set_piece but long discovery returns **0** candidates → locals retained in pack (no composition).
- C/CRO: set_piece local count 0 → integrate no-op for long; other templates unchanged on disk.
- A/B compat frozen packs: set_piece=0 inventory; non-set_piece templates stable (frozen_inventory_only).
