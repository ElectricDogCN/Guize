# GZ-034 独立 Worker 登记交接

Task GZ-034，Issue [#392](https://github.com/ElectricDogCN/Guize/issues/392)，PR [#465](https://github.com/ElectricDogCN/Guize/pull/465)，阶段 `reserved/coordinator`，准确登记基线 `a509cb5f19417d25ba80dd335b0ee90b75687f53`，工作分支 `chore/GZ-034-worker-wheel`。Owner ElectricDogCN，Coordinator、Implementer、Integrator 为 `/root`，Reviewer 为 `/root/gz022_planning_independent_review`，W5 集成序号 1，租约至 `2026-12-09T19:44:40Z`。独占范围是 Worker 的 Python 打包配置、安装回归和自身 Evidence。共享写范围为空。输入契约是 `WORKER-CONTRACT-V1` 和 `WORKFLOW-CONTRACT-V1`，提供任务为已结项的 GZ-008 与 GZ-031。

原受测头 `dc6b73b16f26657b8ef7088737c53f2a5a6a35a2` 的 13 项命令、退出码、完整原文和逐项 SHA-256 可从[准确原生回执](test-results/reservation-source-dc6b73b1.json)恢复，完整官方源见 [#1423](https://github.com/ElectricDogCN/Guize/actions/runs/47189195223)。本次交接修订遵循[原审查意见](https://github.com/ElectricDogCN/Guize/pull/465#discussion_r4790546287)。修订的 [正式 PR](https://github.com/ElectricDogCN/Guize/pull/465) 按准确头记录本轮 13 项再验收和独立审查。[真实文件清单](changed-files.md) 列明全部净变更。[历史同 Wheel 可行性](pre-registration-feasibility.json) 保存原始样本。

Reviewer 拿到修订头后，先核对 PR 的准确 SHA、已修复的交接路径和可恢复原件，再检查完整官方源的 1,140 项，并核对原 1,078 个身份及 30 分钟作业上限。Integrator 等同头独立批准再执行 expected-head 普通合入，随后在实际合并 SHA 上核对 Registry、Program、原生及全量官方 CI。

撤回未合入的候选时，在 #465 保存当前 SHA 和失败回执，关闭 PR 并保留 Issue #392，核对引用后仅清理确定结束的工作分支。合入后若实际登记复验失败，保留实际 SHA 和全部回执，在 #392 建立正规取消或登记修订，按当前 Registry、Program 和任务状态提交准确元数据变更并复验。原始 PR 和提交可作为回退证据。
