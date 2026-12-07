# O5-R1 recovery (cancelled)

Class 16 **IRL-ARM red card / O5** paid run aborted with ENOSPC on `/data2`. O5-R0
audited recovery paths and concluded `RECOVERY_BLOCKED` without a replay harness.

**User decision (2026-12-07):** terminate O5-R1 recovery tool development and any
server-side resume/repaid O5 work. Do **not** consume the remaining 8-call API headroom
for this experiment track.

## Isolation policy

- Nothing in this directory is imported by `11.20sstory_chain/algo/story_video_agent_v3`.
- No `FileReplayProvider` or O5-specific resume runner was added to the generic Story Agent.
- Historical experiment data remains under `research/sportscausal/artifacts/IRL_ARM_red_card_restructuring_O5_*`.

## Canonical closure record

`research/sportscausal/artifacts/IRL_ARM_red_card_restructuring_O5_TERMINATION_v1/TERMINATION.json`

## Future inference

Full formal inference for the 84-match program is planned on **local PC + mobile HDD**,
not on this server track for Class16 O5.