# E场领先守成 — 原始 Story Agent 正式付费实验

**入口**: `run_r3_original_agent.py` + prepared V0；Generator=`DeepSeek-V4.1-Flash` / Planner=`DeepSeek-V4-Pro-0813` / Vision=`Qwen3.7-Plus`。
**未**重跑 V3-R / **未**重渲 V0 / **未**改算法 / **未**读 FanEdit / **未**强制接受。

## 预算与耗时
- HTTP=24/24; est_cost=$0.068072/0.10; wall=1360.43s
- within_cap=True

## 原生交付
- status=ORIGINAL_AGENT_RETURNED; delivery=HUMAN_REVIEW_REQUIRED; release_authorized=False
- main P3 stop_reason=PLANNER_KEEP
- outer: round_02=ACCEPTED_PREVIEW(p3_stop=PLANNER_KEEP), round_03=ACCEPTED_PREVIEW(p3_stop=CAPTION_UNAVAILABLE)
- CAPTION_UNAVAILABLE: **recorded** (4 files); 不宣称完成视觉反思

## P1（6区间）
- interval_01: status=UNVERIFIED_HYPOTHESES n_hyp=5 cost=0.00249045
- interval_02: status=UNVERIFIED_HYPOTHESES n_hyp=5 cost=0.0022949999999999997
- interval_03: status=NO_HYPOTHESES_OR_INSUFFICIENT n_hyp=0 cost=None
- interval_04: status=UNVERIFIED_HYPOTHESES n_hyp=5 cost=0.0029990999999999998
- interval_05: status=UNVERIFIED_HYPOTHESES n_hyp=5 cost=0.0026076
- interval_06: status=UNVERIFIED_HYPOTHESES n_hyp=3 cost=0.0011535

## 进球/终场（正式Final vs 探索预览）
- Formal final EDL (`99_final/final_edl.json`): n=7; 267/269/271 retained; 273 absent; 265 retained
- Exploratory ACCEPTED_PREVIEW (非 IMPROVED):
  - v0: n=7 dur=93.229 267/269/271=True/True/True 273=False 265=True
    `/mnt/data4/migu/CasualStoryAgent/E_lead_preservation_long_preview_v1/E_RAW_lead_preservation_v0_story_clean.mp4`
  - v1: n=9 dur=134.56 267/269/271=True/True/True 273=False 265=True
    `/mnt/data4/migu/CasualStoryAgent/E_lead_preservation_long_preview_v1/E_RAW_lead_preservation_v1_story_clean.mp4`
  - v2: n=12 dur=182.695 267/269/271=True/True/True 273=False 265=True
    `/mnt/data4/migu/CasualStoryAgent/E_lead_preservation_long_preview_v1/E_RAW_lead_preservation_v2_story_clean.mp4`
  - v3: n=16 dur=246.875 267/269/271=True/True/True 273=False 265=True
    `/mnt/data4/migu/CasualStoryAgent/E_lead_preservation_long_preview_v1/E_RAW_lead_preservation_v3_story_clean.mp4`

## claim_boundary
ACCEPTED_PREVIEW is not quality IMPROVED; release_authorized only from native gates

