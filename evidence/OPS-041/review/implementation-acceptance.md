# OPS-041 夹具实施验收

夹具会复制等待中的普通 Task 及其检查点。现行快照和原 #391 失败快照分别通过相同的 14 项 Schema 用例。现有等待用例同时验证完整副本通过，以及删去副本检查点后校验拒绝。生产 Schema 校验器沿用原对象。[夹具回放清单](https://github.com/ElectricDogCN/Guize/blob/13d1aa4a6d5691e9638602da30ef906af3286129/evidence/OPS-041/fixture-replay/SHA256SUMS) · [原始失败 #1295](https://github.com/ElectricDogCN/Guize/actions/runs/46590677430)

实施 PR #395 的固定源 `13d1aa4a6d5691e9638602da30ef906af3286129` 从 `c2dace852d87ebad2ca3d421dba809e4e14e15a4` 审查。普通合入后的实际主线 `e836f8b492dd5a9432c237f689493e6f2b3561c7` 保持预览树 `2d4389ef838c9966c1d20a9a061fbf944d25fdc0` 及同顺序父提交。[实施 PR #395](https://github.com/ElectricDogCN/Guize/pull/395)

| 验证 | 检查结果 | 最长作业 |
| --- | --- | --- |
| [官方源 #1298 第 1 次](https://github.com/ElectricDogCN/Guize/actions/runs/46601570152) | 五个作业，1,123 项各执行一次，包含原 1,078 项 | 1,024 秒 |
| [实际主线 #1299 第 1 次](https://github.com/ElectricDogCN/Guize/actions/runs/46606283168) | 五个作业，1,123 项各执行一次，包含原 1,078 项 | 854 秒 |

实际主线的 13 项原生检查全部退出 0，27 份原始文件清单的 SHA-256 为 `5fe6637ff180e7edb65038c3e9a0e5eeb64873dbac28258a8ec483c8da6a88aa`。实际 CI 验证回执为 `53cb5451dbbc4a0ec23591f5b62571d483db52864e184653b65ddb2d2d059599`。独立源授权与实际验收回执分别为 `f79317c1a43e43d14bceaa33dd761204c06b0a022d980a9db658cca5c86f0b74` 和 `2e3f86a7aab3f8a97bce3a3b305a041be8bf8480155c48f1267e6053800d64ab`。实际验收确认可进入正常 Review。该阶段继续读取开放的跟踪议题 #393。[同头审查](https://github.com/ElectricDogCN/Guize/pull/395#pullrequestreview-6127430304) · [跟踪议题 #393](https://github.com/ElectricDogCN/Guize/issues/393)
