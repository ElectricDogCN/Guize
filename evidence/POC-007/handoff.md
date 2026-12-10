# POC-007 本地播放入口实施交接

## 第 66 轮结项

Status: PASS — 已合入实测与独立审查通过。

POC-007 对应 [#315](https://github.com/ElectricDogCN/Guize/issues/315)。结项分支为 `chore/POC-007-completion`，目标基线为 `76f6430f097ed52f8a1046b5ce1cbe35213dd7c2`，候选提交由 PR 的 head SHA 识别。登记为 [#556](https://github.com/ElectricDogCN/Guize/pull/556)，结项来源为 [#558](https://github.com/ElectricDogCN/Guize/pull/558) 的实际合入提交 `35bea37a94486ecfda19d23642362e1337e3d4f4`。独立审查回执由 [#559](https://github.com/ElectricDogCN/Guize/pull/559) 合入。

角色沿用登记。协调人为 `program-coordinator-agent`，实施人为 `/root`，登记审查人为 `/root/independent_review`，集成人为 `integration-agent`。本阶段角色为 `integrator`。依据 Task Spec v2、Program Plan v1、Active Work v1 和 Completion Ledger v1，交付 `POC-07-EVIDENCE`。原共享路径为 `adr/**` 和 `specs/poc/results-index.yaml`，集成顺序为 `poc-results` 第 3 位。

本候选更新任务规格、Program Plan 的任务及 POC 状态、Active Work、完成账本及本任务的 summary、commands、test-results/README 和 handoff。正式 [结果索引](profiles/local-v1/v1/index.yaml) 对应八项本地测量。[执行签核](profiles/local-v1/v1/attempt-20261210T081000Z/result-signoff.json) 绑定 86 份原件。生产公网资格继续按原计划验收。

[正式实测 PR CI #1620](https://github.com/ElectricDogCN/Guize/actions/runs/48503456881) 和 [审查 PR CI #1623](https://github.com/ElectricDogCN/Guize/actions/runs/48507435319) 的五项作业均成功，退出状态为 0。[结项验证命令](commands.txt) 对应本候选，官方作业结论按候选 PR 的 head 查询。

集成人核对候选 head、目标基线、独立审查、官方 CI 和未解决审查线程。负责人批准并合入后，复验实际主线及名额占用。合入前可关闭候选 PR 撤回此次变更，合入后按仓库治理流程另提受审回退。

## 第 62 轮激活

实际基线为 `21256e72baca09f2b66008b0e1b57c8e0a665477`，沿用登记分支 `chore/POC-007-reregister`。本候选状态为 `in_progress`，角色为 `implementer`。独立审核人、集成人、租约和共享范围顺序沿用登记。以该 PR 的 head SHA 识别候选提交，按 [七项复验与最小重跑清单](round-62-qualification.md) 审查结论及剩余工作。候选实际文件由 `git diff --name-status 21256e72baca09f2b66008b0e1b57c8e0a665477 HEAD` 列出，离线命令及状态见 [回执](test-results/round-62-offline.txt)。官方门禁以该 head 对应的 PR 作业为准，停在激活候选供 Owner 审批。合入前可撤回候选，合入后依本任务正常生命周期收口。

## 本轮恢复登记

本轮候选基线为实际 `main` 的 `97a7f1d4c7c41bacca3fa59acdebf6aef14a96e4`，跟踪 [#315](https://github.com/ElectricDogCN/Guize/issues/315)，分支为 `chore/POC-007-reregister`。候选提交以该分支 `git rev-parse HEAD` 和 PR head 核验。状态为 `reserved`，本阶段角色为 `coordinator`。租约为 `2026-12-09T18:16:18Z` 至 `2026-12-16T18:16:18Z`（168 小时）。

协调人为 `program-coordinator-agent`，实施人为 `/root`，独立审核人为 `/root/independent_review`，集成人为 `integration-agent`。Task Spec v2、Program Plan v1、Active Work v1，消费 GZ-010 交付的 `POC-PROTOCOL-V1`，输出 `POC-07-EVIDENCE`。保有 `poc-results` 第 3 位，以及 `adr/**` 和 `specs/poc/results-index.yaml` 的共享写入约定。

本次变更为 `specs/tasks/POC-007.md`、`specs/coordination/program-plan.yaml`、`specs/coordination/active-work.yaml`、本交接及 [恢复登记记录](reservation-resume.md)。以下命令用于登记验证，实际退出码和官方作业由登记 PR 绑定。

```bash
git diff --check 97a7f1d4c7c41bacca3fa59acdebf6aef14a96e4 HEAD
python scripts/check-task-file.py --task POC-007
python scripts/check-evidence.py --task POC-007
python scripts/check-program-plan-transitions.py --base-ref 97a7f1d4c7c41bacca3fa59acdebf6aef14a96e4 --head-ref HEAD --task POC-007 --branch-name chore/POC-007-reregister
python scripts/run-agent-coordination-gate.py --base-ref 97a7f1d4c7c41bacca3fa59acdebf6aef14a96e4 --head-ref HEAD --task POC-007 --branch-name chore/POC-007-reregister
```

协调和集成先复核同一候选的改动范围、租约与三个官方测试分片，将实际 Controls 结果交负责人处理。负责人合入后，实施人从届时实际 `main` 承接独立激活，再按 [七项复验](reservation-resume.md#结项所需的七项资格复验) 核验固定归档。候选合入前可撤回，合入后按正常流程释放本次租约。


## 上一阶段实施交接

对应 [#315](https://github.com/ElectricDogCN/Guize/issues/315)。工作分支为 `chore/POC-007-local-range`，以已验登记实施基线 `e0ded7aeacd749f60bdcf9838a0f8c96ce8e1416` 建立。本次同步的实际目标为 `c2df8e74c5956f4b4ee41fda01d99b9ef457fcfb`，当前候选 SHA 用 `git rev-parse --verify HEAD` 读取。共享历史校验已由 [PR #368](https://github.com/ElectricDogCN/Guize/pull/368) 实施并在实际 [CI #1253](https://github.com/ElectricDogCN/Guize/actions/runs/46406669221) 通过。

本阶段 in_progress，协调人为 `program-coordinator-agent`，实施人为 `/root`，独立审核人为 `/root/independent_review`，集成人为 `integration-agent`。租约从 `2026-11-26T14:30:06Z` 到 `2026-12-03T14:30:06Z`，集成顺序 3。Task Spec v2，Program Plan v1，Active Work v1，输入契约 POC-PROTOCOL-V1。

当前阶段提交本任务实现、文字证据和生命周期镜像。[变更清单](changed-files.md) 记录具体路径。ADR 与结果索引留至正式结果资格后的独立更新。

## 固定实测与验证

固定实测源码为 `e12c0bca286d8ca85817f6467a83191b44068f72`，Git 受测实现树保持一致。本次记录只复用原本地 TLS、OpenList 和 Range 实测原件。规范中的生产公网验收仍由对应生产阶段承接。[POC-007 规格](../../specs/poc/plans/POC-007.yaml)

治理修订的隔离基线已对同一实现完成七项原生门禁，容器原件清单 SHA-256 为 `04e19551fe0862d2e62c74fe360b2a85fd445a75381abf7a0a9a4acc6a159a4b`。早期工作树覆盖方式只用于确认历史判定，范围和协调按规定拒绝有未提交代码改动的检出。正式实施使用干净提交、[当前命令](commands.txt)、同头独立审查和完整官方 CI。[历史门禁跟踪 #359](https://github.com/ElectricDogCN/Guize/issues/359)

审核人核对实际目标、任务范围、写入顺序和同头 CI。通过后集成人普通合入，复验实际主线。正式结果阶段继续用原件完成资格验证。发布前可撤回候选，合入后用本任务受审的后继修订处理回退。

实际主线 `21af237661396b716364c0ba29b177105c916e70` 上的固定候选 `d1050922d56333dd55301278c86c91943a13e0a5` 已通过七项原生门禁。原生命令、退出码、现行 SHA 和原件摘要见 [实际预检回执](test-results/current-implementation-controls.json)。本次新目标同步以原受测实现树保持一致为条件，并由精确官方源 CI 复验。

## 历史交接

### 初始实施与登记

## 实施基线

工作分支 `chore/POC-007-local-range` 从已验实际主线 `e0ded7aeacd749f60bdcf9838a0f8c96ce8e1416` 建立。本轮开始准备样本和环境。正式样本与执行窗口按既有 `local-v1` 规格单独批准。[实际主线 CI #1168](https://github.com/ElectricDogCN/Guize/actions/runs/45851386217)

## 登记身份

[Issue #315](https://github.com/ElectricDogCN/Guize/issues/315) 的登记基线为 `4c83731f60449abd1749cb2be1568c195f42f443`，登记分支为 `chore/POC-007-local-range-reservation`，工作分支为 `chore/POC-007-local-range`。集成顺序为 3。

协调人 `program-coordinator-agent`，实现人 `task-owner-agent`，审核人 `independent-review-agent`，集成人 `integration-agent`。登记租约从 `2026-11-26T14:30:06Z` 至 `2026-12-03T14:30:06Z`。

## 输入与范围

- 使用 GZ-010 的 `POC-PROTOCOL-V1` 和 [POC-007 规格](../../specs/poc/plans/POC-007.yaml)。
- 固定 `RES-LOCAL-ACCESS-PATH`、`RES-OPENLIST-LOCAL`、`SAMPLE-RANGE-LARGEFILE` 及证书、工具版本与批准的阈值。
- 本地测试以真实服务和合成数据验证正常播放入口，记录 TLS、Range、授权边界、限流、流式传输及环境清理。生产网络验收沿用原规格。
- 共享 ADR 与结果索引依 `poc-results` 集成顺序更新，当前变更见 [登记清单](changed-files.md)。

## 验证与交接

[登记命令](commands.txt) 的退出状态由提交和 PR 绑定。集成人在完整官方源检查和审核通过后合并并复验实际主线。工作分支从已验主线开始，固定实验环境与样本，保存测量、原始结果与回收记录。

候选合入前可撤回。合入后依据正常生命周期取消自身登记，保留审查与证据记录。
