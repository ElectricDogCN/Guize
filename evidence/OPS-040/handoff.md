# OPS-040 登记交接

[Issue #280](https://github.com/ElectricDogCN/Guize/issues/280) · 分支 `chore/OPS-040-recorded-poc-qualification-repair` · 实际基线 `85b0e285213757ff6b20c37ca46a78fbdcf53470`。

当前 reserved，协调、实施和集成由 /root 负责，独立审查人为 /root/gz022_planning_independent_review。租约从 2026-12-01T14:28:14Z 至 2026-12-08T14:28:14Z。Foundation 集成顺序 32，共享路径为空。消费 Program、Task Spec 与 Active Work 契约。

登记与实际主线验收通过后再实施。若登记范围不符，仅撤回本候选或依法收口自身登记。见 [命令](commands.txt) · [范围](scope.json)。

## 实施交接

实际登记 `815548cb41e2ec8a73aef694d8a20955bfad5471` 通过完整官方源与实际主线 CI。先按 `e62f3e81ff08556b736ddb3880c60c355484d807` 激活登记，再在 `1509e25a3f5f82123f13de0bddf740dd0d6e31c5` 修订两条校验器路径。固定 POC 实测归属、三条配套保护路径及其他任务保持原对象。后续正常合并以完整官方与独立审查为准，实际实施验收后复用专用容器核对一次 POC-003 与 POC-005 的固定原件。[登记 #404](https://github.com/ElectricDogCN/Guize/pull/404) · [实际登记 #1317](https://github.com/ElectricDogCN/Guize/actions/runs/46680502924) · [定向回执](implementation/recorded-source-validation.json)

实施定向复核在 `3588e8aac1b858a56f8ca9700eae5f3159df542c` 增加实际主线归属逐条验证。普通源分支和 PR 预览可引用早先已实际合入的历史边，未合入的边必须经过原有门禁。原始 POC 资格待实际实施上固定原件验收。[源码对照](./implementation/preview-canonical-landing-validation.json)

PR #405 审查修订在 `be8a1a2966d5010105126bb951b8444559902669` 通过 15 项定向测试。上一源提交的官方 CI 结果保留在原提交，修订后的源和实际主线执行各自的完整 CI。POC-003 与 POC-005 的当前资格仍待实际主线上的归档复验。[审查修订回执](implementation/review-boundary-validation.json)

PR #405 等待检查点范围修订在 `0296a2897086c5b126fe792239bc8f92aa2c23b6` 通过 15 项定向回归。原等待检查点规则优先于登记草稿与结项的延后校验。新头仍分别运行完整官方源与实际主线验证，两个原 POC 继续按固定归档复核。[定向回执](implementation/wait-checkpoint-boundary-validation.json)

## 临时 CI 维护登记

#421 的官方 #1351 通过原有 1,124 项测试，治理控制达到 30 分钟上限。实际主线 `31bb72f2fcd2f0bef72fe5fad33b6446a6fa5a65` 作为维护登记父基线。继续使用已登记的 OPS-040 角色及有效租约。登记切换到四条原生治理文件，维护期间仅保留原两条 POC 校验器作为固定输入。登记及实施的源和实际主线各自执行完整官方 CI 与独立审查。维护完成后单独恢复两条原范围，继续 #420 的固定资格修复。

固定意图 `ci-maintenance-intent-v1.json` SHA-256 `1495d34e6bca2dde0096313065d7a2e65ad38d70c8e86f3a74e10e42a62b921e`。此阶段提交自身元数据与证据，实施必须等待实际登记验收。原 #1351 结果按取消保留，完整官方源和实际主线检查均继续执行。[CI 数据和修复范围](https://github.com/ElectricDogCN/Guize/issues/343#issuecomment-7344871731)

#422 官方 #1353 的三个分片共 1,124 项通过，治理控制在代理协调检查中达到 30 分钟上限。此候选将任务登记为受阻并保留当前租约，提交内容仅为登记元数据及证据。正式实施必须等待独立审查以及登记源和实际主线的完整官方 CI。

## 激活临时 CI 维护登记

#423 的同头审查及完整官方源 #1354 通过，实际普通合并 `60771fc35c37c2e5054ca388dbe6543e76029614` 的完整官方 #1355 和独立终验均已通过。源和实际主线各核对 1,124 项测试及原 1,078 项，30 分钟上限保持。此阶段仅更新 OPS-040 任务、Program、Registry 与交接，将状态切换为 `in_progress`，使用原 Implementer、Reviewer、Integrator 和租约。四条维护路径、原两条 POC 校验器、三条共享输入及固定意图继续绑定实际登记。待本阶段的完整官方源和实际主线 CI 与独立审查通过后，从受验主线开始维护实现。[维护登记 #423](https://github.com/ElectricDogCN/Guize/pull/423) · [实际登记 CI #1355](https://github.com/ElectricDogCN/Guize/actions/runs/46893777046)

## 恢复原 POC 资格维护范围

#425 的实际合入 `9973821278df2e5a2d8214c1618b43a4112c7b13` 已通过完整官方 CI #1359、原生检查和独立终验。这个范围恢复只改本任务登记、Task 和交接，另保存固定恢复回执。恢复精确两条 POC 校验器路径，保留原租约、角色、固定 Git 对象和验收阈值。原实验、批准和结果不重新签署。待本阶段独立审查及完整官方源和实际主线验收通过后，再从受验主线推进原资格修复。[实际实施 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46917212021)

## 接续固定 POC 归档的源码资格

实际范围恢复 `b979e78ed7185d04c55e052f80bafeb05a5a9921` 已通过完整官方 CI #1362、九项本地检查与独立审查。接续 #420 的本地 OpenList 归档资格修复，固定原模块、计划、共享输入和批准记录。沿逐边历史校验验证 #418 的结项命令校正。ATS 热缓存撤权及百万文件实验使用各自已经验收的原件，按受测输入和当前校验器复验适用性。[实际 CI #1362](https://github.com/ElectricDogCN/Guize/actions/runs/46927408537)

## CI history audit maintenance scope

Metadata-only scope registration on accepted main for the #343 workflow issue. The original role assignments, lease, source repair receipts and implementation stay pinned. A subsequent source and actual-main acceptance is required for any scope change.

## #343 范围登记与交接

OPS-040，Issue #280、#343，现行基线 d7bf95d424ba73b12cd68c531ac79434cff798e9，登记分支 chore/OPS-040-ci-history-dedup-admission。在固定源完成原生与完整官方门禁并独立审查，再在实际登记主线复验。实际登记终验后单独激活。性能实现验收后保持原生治理范围，继续正常 Review 和 Completion。原 POC 写入已完成。保护现有两 Git 对象及固定历史资格，范围保持到结项。

独立 Reviewer 复核固定头、实际差异、完整官方结果、失败传播、全部现行测试和 30 分钟上限。

```bash
python scripts/check-program-plan-history.py --base-ref d7bf95d424ba73b12cd68c531ac79434cff798e9 --head-ref HEAD --task OPS-040 --branch-name chore/OPS-040-ci-history-dedup-admission
python scripts/run-program-lifecycle-gate.py --base-ref d7bf95d424ba73b12cd68c531ac79434cff798e9 --head-ref HEAD --task OPS-040 --branch-name chore/OPS-040-ci-history-dedup-admission
python scripts/run-agent-coordination-gate.py --base-ref d7bf95d424ba73b12cd68c531ac79434cff798e9 --head-ref HEAD --task OPS-040 --branch-name chore/OPS-040-ci-history-dedup-admission
python scripts/run-task-scope-gate.py --task OPS-040 --base d7bf95d424ba73b12cd68c531ac79434cff798e9
```

## #343 治理维护激活

实际登记主线 a56c98d0ac86befff8ea90b2d145ca9c60c2a4ca 已通过完整实际 CI 和独立终验。本次只激活原六条治理权限，保持既有 POC 原件和生命周期顺序。需等待该激活在固定源和实际主线都通过检查后再写性能代码。

## #343 治理历史审计去重实施

以真实激活主线 `796b15c7b41116b328534472dced210d7780b526` 为基线，按六条独占治理路径实施。协调和范围继续分别执行与报告，只在一个进程内复用同一固定 Git 视图的成功历史检查。租约可能在本作业内到期时执行原生检查。Scope 保留原 main 基线；其余实时检查、每作业 30 分钟和既有测试继续适用。

原 #428 固定源上的隔离诊断与补丁绑定见 [诊断摘要](ci-history-dedup-rehearsal-summary.json)。本次实际代码的正式性能与结论以自己的完整官方源和实际主线回执为准。

## PR #431 实施验收

实际主线 `925cd2fd231094c3f0bd618d17a04bbc115fce36` 已通过完整源和主线官方检查、原生复验及独立接受。两个原生门禁继续各自判定，收集 1,135 项并保留原始 1,078 项。当前步骤只提交 Review 元数据和固定回执。官方、独立接受与实际原生回执的 `recordText` 保存原字节，可按 UTF-8 恢复后核对 `rawSha256`。

[实际独立接受](review/ci-history-dedup-pr431/acceptance.json) · [源官方](review/ci-history-dedup-pr431/source-official.json) · [实际官方](review/ci-history-dedup-pr431/actual-official.json)

保留 #428 已公开归档的原字节，记录 #427 合入时的正式 POC 资格。[原资格记录](review/ci-history-dedup-pr431/historical-pr428-proof.json)

## OPS-040 正常结项

Status: COMPLETED

实施 PR #431 合入 `925cd2fd231094c3f0bd618d17a04bbc115fce36`，正常 Review PR #432 合入 `6850a8f4b40c93345260785979e090c817a5aff2`。源与实际官方各 1,135 项通过，独立终验接受，Issue #280 的 completed 状态已回读。正式结项候选继续执行完整官方验证。

[正式验收原件](completion/normal-review-receipts.json) · [#409 历史原件](completion/historical-pr409-proof.json)
