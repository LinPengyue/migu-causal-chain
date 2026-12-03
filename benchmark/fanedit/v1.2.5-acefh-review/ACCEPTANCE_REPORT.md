# FanEdit v1.2.5-ACEFH-review Acceptance

- Branch tip: bbe8fa63a7824f540143d6239aa51b009a4ef791
- Parent ZIP SHA256: b312d39076cb622925d1cd4905791e93748dd23a1624b2766c5203b1c6b346c5 (match expected)
- New ZIP SHA256: 57873c6505a494b70c92ac891f7d1796cccbee42d3822f663c85ce2077da06c1
- Counts: 84 / 105 / 24626 / 674 / 172 / story_segments 1524→1529
- ST-194: 10→15 segs; +60.88s; original bindings preserved=True
- H development_exposure → known_development; known_dev_matches=9
- Evaluator regression: PASS (12 cases)
- HTTP=0; 交付_out unmodified
- all_pass=True

## Old-input retrospective (not formal new-input result)
- penalty_shootout_v0_old_input: SegF1=0.9333 mIoU=0.8577 StoryR@0.5=1.0 EventF1=0.717391304347826
- penalty_shootout_formal_final_old_input: SegF1=0.9333 mIoU=0.8577 StoryR@0.5=1.0 EventF1=0.717391304347826

## Sixth-kick annotation conflict
第6次主罚：Penalty/Shot 称被扑，而原始 ann_0153 标注为射中门柱/横梁链。本轮不擅自修改该结果或短链标签。

