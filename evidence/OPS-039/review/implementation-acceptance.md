# OPS-039 实施验收

实施把固定 POC 证据资格修订限定到可核对的任务、输入和写入范围。两个审核器文件由后继任务独立登记，计划保持 active。五条已登记输入及同行登记保持一致。本次实施通过实际主线复验，跟踪议题 #390 继续开放。[实施 PR #401](https://github.com/ElectricDogCN/Guize/pull/401) · [同头审查](https://github.com/ElectricDogCN/Guize/pull/401#pullrequestreview-6131542545) · [跟踪议题 #390](https://github.com/ElectricDogCN/Guize/issues/390)

固定源 `d8ea1d39b4248b6768961e5d53cd74f32f5f858d` 从 `d5619fc661991ccc8431d9841f3126962c914d32` 审查。实际合入 `eed6d9c8049cbc454c0fc158a06f89caa6fb9edd` 与源 CI 预览具有相同的树 `1f538fdfbab980af41cfc5bdc05bc3b1ff0af136` 和相同顺序的父提交。

| 验证 | 结果 | 最长作业 |
| --- | --- | --- |
| [官方源 #1310 第 1 次](https://github.com/ElectricDogCN/Guize/actions/runs/46646757135) | 5 个作业通过，1,124 项各执行一次，逐项保留原 1,078 项 | 889 秒 |
| [实际主线 #1311 第 1 次](https://github.com/ElectricDogCN/Guize/actions/runs/46649840852) | 同一套 5 个作业和 1,124 项全部通过 | 1021 秒 |

实际主线的 13 项原生检查全部通过，保留 27 份原件。原件清单 SHA-256 为 `0e99b946fa5943e096519ba1ecfbf8073945b939fd10b0ddae408a9fa3f2dd90`。

| 回执 | SHA-256 |
| --- | --- |
| 源官方 CI | `bed51302e4b018dd124ab4d3b31eab3393307b4c2438359dd77d3f1ba31547cc` |
| 实际官方 CI | `cdfb734232860ff9f3d473e385ea157cb19ee748614e5c0502d85367b058b086` |
| 实际原生检查 | `e286e0f7f8ef8387fcaa32f660f558cccd68222d00013b8ce06e6270bac99e11` |
| 独立源审查 | `57731254e6d1cec7303eaf91046241948470763090c4c9af8029c6afabd3de06` |
| 独立实际验收 | `02c8c3ae68e27863c6d1c308f68d0b263ebad8638e7a11dd4dbc5b7c6088aa01` |

实际终验允许推进正常 Review。该阶段提交验收记录及任务角色转换，后续结项和受保护文件修订各自完成正式验证。
