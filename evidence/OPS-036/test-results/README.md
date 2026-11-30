# OPS-036 固定代码源验证

代码源 `9b07bc385e455bd5203d430f65b33e8a4104e062` 的 13 项原生检查通过。有效范围检查随任务说明修复在 `c7415161cedee15a9d0aae821c79da9f16f5f2a4` 通过，同头 Task 与生命周期检查通过。任务说明采用实际冻结基线后，`e27382a4d9f1be4b6c1b76c768fd1af7628b60eb` 的 14 项记录检查通过。直接 POC 套件 236 项通过，包含原 224 项及新增 12 项。

- `POC-03` 已在固定代码源上以原件通过，用时 79.986 秒。
- `POC-05` 已在固定代码源上以原件通过，用时 783.429 秒。

原件逐路径摘要、日志和 JUnit 摘要见 [本地验证](../source-qualification-recovery-v1/local-source-verification.json)。实施候选的完整官方 CI 和实际合入主线复验另行归档。

## 历史登记及冻结记录

# OPS-036

登记对应的本地与官方执行结果待固定源和实际主线验证后填写。

## 当前冻结

状态待执行。实际登记的成功记录只证明登记阶段。

## 侧分支历史修订 aaf569f4923ec117cab8110ae65585ae2eddcf19

237 项直接回归通过，保留上一固定源码全部 236 项。14 项原生控制退出 0。两份固定原件复验逐项核对 304 条路径。

- `POC-03` 退出 0，用时 63.809 秒。
- `POC-05` 退出 0，用时 903.815 秒。

[修订版验证](../source-qualification-recovery-v1/side-history-source-verification.json)

## 冻结写范围修订及实际主线复验

固定代码源 `982a522bb3a548fd12040ed3f3c3b171d32c935e` 的 239 项直接回归通过。原 224 项逐项保留。源码和实际主线的官方 CI 均通过 1,105 项，最长作业分别为 1,047 秒和 896 秒。[源码回执](../source-qualification-recovery-v1/frozen-writes-source-verification.json) · [源码 CI #1238](https://github.com/ElectricDogCN/Guize/actions/runs/46097704827) · [主线 CI #1239](https://github.com/ElectricDogCN/Guize/actions/runs/46100331131)

实际主线 `dccd9524e9e72213a83e30522e69a9b52af43ed8` 复算了 304 条原件路径摘要。`local-v1` 的 POC-003 ATS 与热缓存撤权资格复验退出 0，用时 335.220 秒。POC-005 百万文件资格复验退出 0，用时 1,417.499 秒。[实际主线两项复验记录](../source-qualification-recovery-v1/actual-main-profiles-dccd9524e9e7/result.json)

实际主线的计划完整性、生命周期和协调检查均退出 0。隔离复跑的完整原生治理和 `make verify` 分别通过 1,105 项，用时 2,138.58 秒和 2,176.91 秒。原生治理 JUnit 逐项匹配正式用例清单，失败、错误和跳过均为零。首次容器验证出现 pytest 子进程参数继承和 Git 环境问题，定向十项通过后再次完成两项完整运行。[实际主线证明与原始日志](../source-qualification-recovery-v1/proof-dccd9524.json)

## 归档刷新提交的原生验证

官方 #1240 的 1,105 项测试完成，其中 1,104 项通过。治理控制和唯一失败用例均要求 OPS-036 的登记基线与实际目标 `dccd9524` 一致。更新后的固定提交 `666326c13a28fed63cbdf92560644e4856addbf3` 通过同一用例及全部三项直接治理控制。

完整原生治理通过 1,105 项，用时 1,868.21 秒，JUnit 与正式清单逐项一致，零失败、错误和跳过。`make verify` 保留全部检查链，1,105 项通过，用时 1,772.79 秒。[首次归档官方运行 #1240](https://github.com/ElectricDogCN/Guize/actions/runs/46345656592) · [刷新恢复证明与原始日志](../source-qualification-recovery-v1/proof.json)

## 实际维护与恢复

实际历史修复 `d74fab7c7674a21a41d020733c41d0e36fa7fb5e` 完整通过官方源与实际主线 CI 和独立审查。1,110 项含所有原 1,109 项和最初 1,078 项。实际维护实施 `21af237661396b716364c0ba29b177105c916e70` 与原范围恢复 `c2df8e74c5956f4b4ee41fda01d99b9ef457fcfb` 的源和主线分别通过完整官方 CI 与独立审查。先前的两轮各审查 1,109 项，覆盖上一版 1,105 项及原 1,078 项。固定原始 ATS 与百万文件报告见 [原资格回执](../source-qualification-recovery-v1/proof.json)。现行资格的角色导入修订由 [#359](https://github.com/ElectricDogCN/Guize/issues/359#issuecomment-7277250344) 另行验收。

Status: PASS — actual maintenance implementation and original scope restoration completed. The Completion PR has its own source and main CI.

[实际维护与恢复验收](../accepted-maintenance-main-21af2376/acceptance.json)
