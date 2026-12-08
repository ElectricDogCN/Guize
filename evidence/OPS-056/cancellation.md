# OPS-056 cancellation

Task: OPS-056
Transition: reserved -> cancelled
Reason: Project Readiness rejected removal of GZ-013's dependency on POC-007 because GZ-013 consumes `POC-07-EVIDENCE` and would lose its path to the producing task. [PR #550](https://github.com/ElectricDogCN/Guize/pull/550) closed without a merge. The [execution issue #546](https://github.com/ElectricDogCN/Guize/issues/546) tracks the withdrawn revision.
Retained Artifacts: The [original planning declaration](planning-revision.json), existing Evidence and [registration PR #549](https://github.com/ElectricDogCN/Guize/pull/549).
Validation: FAIL. The existing Program transition checker rejected the cancellation because it requires the original typed V1 split. OPS-056 registered an `edit-planned-task` declaration in `planning-revision.json`.

## Handoff

The cancellation candidate releases the OPS-056 activity slot and high-risk lease on merge. GZ-013 continues to consume the contract supplied by POC-007. After a valid cancellation reaches main, a separate reservation for [POC-007 #315](https://github.com/ElectricDogCN/Guize/issues/315) uses that actual main as its base.

To withdraw this candidate before merge, close the cancellation PR. The original declaration and the proposed GZ-013 edit remain traceable through the registration and closed implementation PR.

## Reproduction

Run from the cancellation candidate checkout. The task file, Evidence contract and Program Plan integrity checks passed locally. The transition check exited 1 with `Foundation planning cancellation OPS-056 rejected: Foundation planning cancellation requires the original typed V1 split`.

```bash
python -X utf8 scripts/check-task-file.py --task OPS-056
python -X utf8 scripts/check-evidence.py --task OPS-056
python -X utf8 scripts/check-program-plan-integrity.py --base-ref 48da2c40b6269da056c70a8efb201f550e25e148
python -X utf8 scripts/check-program-plan-transitions.py --base-ref 48da2c40b6269da056c70a8efb201f550e25e148 --head-ref HEAD --task OPS-056 --branch-name chore/OPS-056-cancellation
```
