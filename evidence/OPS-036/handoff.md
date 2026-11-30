# OPS-036 正常结项交接

## 当前身份

OPS-036 对应 [#357](https://github.com/ElectricDogCN/Guize/issues/357)，结项分支 `chore/OPS-036-normal-completion`，实际目标 `d74fab7c7674a21a41d020733c41d0e36fa7fb5e`。当前提交 SHA 用 `git rev-parse --verify HEAD` 固定。协调、实施与集成人为 `/root`，独立审查人为 `/root/independent_review`，原租约至 2026-12-04T20:46:43Z。本次只写本任务结项元数据和文字证据，集成顺序 28。

实际历史修复 `d74fab7c7674a21a41d020733c41d0e36fa7fb5e` 完整通过官方源与实际主线 CI 和独立审查。1,110 项含所有原 1,109 项和最初 1,078 项。实际维护实施 `21af237661396b716364c0ba29b177105c916e70` 与原范围恢复 `c2df8e74c5956f4b4ee41fda01d99b9ef457fcfb` 的源和主线分别通过完整官方 CI 与独立审查。先前的两轮各审查 1,109 项，覆盖上一版 1,105 项及原 1,078 项。固定原始 ATS 与百万文件报告见 [原资格回执](source-qualification-recovery-v1/proof.json)。现行资格的角色导入修订由 [#359](https://github.com/ElectricDogCN/Guize/issues/359#issuecomment-7277250344) 另行验收。 [实际维护与恢复验收](accepted-maintenance-main-21af2376/acceptance.json)

结项退还本任务原生两路径的活动登记，原 POC 合同仍按各自正式准入。独立审核人核对最新维护实施身份、真实结项 Issue、同头全部原生及官方检查。集成人普通合入并复验实际主线，再逐条清理已结束远端分支。结项未通过时沿用本阶段原登记，并在固定源上回修。已合入的元数据修订按正式流程处理。

Status: PASS — actual maintenance implementation and original scope restoration. Completion workflow runs separately on the fixed candidate.

## 本轮范围

沿用 Program Plan v1、Task Spec v2、Active Work v1 和集成顺序 28。共享写入为空。

- `evidence/OPS-036/accepted-history-isolation-main-d74fab7c/acceptance.json`
- `evidence/OPS-036/accepted-history-isolation-main-d74fab7c/independent-review.original.json`
- `evidence/OPS-036/accepted-maintenance-main-21af2376/acceptance.json`
- `evidence/OPS-036/accepted-maintenance-main-21af2376/implementation-independent-review.original.json`
- `evidence/OPS-036/accepted-maintenance-main-21af2376/scope-restoration-independent-review.original.json`
- `evidence/OPS-036/accepted-review-main-dcd4597d/acceptance.json`
- `evidence/OPS-036/accepted-review-main-dcd4597d/independent-review.original.json`
- `evidence/OPS-036/commands.txt`
- `evidence/OPS-036/handoff.md`
- `evidence/OPS-036/summary.md`
- `evidence/OPS-036/test-results/README.md`
- `evidence/OPS-036/test-results/completion-rehearsal-6a2fa9a2.json`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/tasks/OPS-036.md`

回读真实 Issue #357 的 closed/completed 状态，再对固定结项候选执行 Task Spec 的现行命令。源与实际主线的完整官方 CI 和独立复核分别留档。前一候选在相同 Git 交叉场景的失败保持原记录。

实际终验依据见 [历史修复实际验收](accepted-history-isolation-main-d74fab7c/acceptance.json)。先前的 [维护实施独审](accepted-maintenance-main-21af2376/implementation-independent-review.original.json) 及 [范围恢复独审](accepted-maintenance-main-21af2376/scope-restoration-independent-review.original.json) 按原件留档。

结项预演 `6a2fa9a2df2c3b22b2f1e2266b04a34ad672637b` 使用相同主线和实施引用，11 项原生检查退出 0，实际 Issue #357 按官方 HTTPS 读取。预演自身没有取得实际实施验收，改用本候选的正式固定证据后分别再验。 [结项预演原件摘要](test-results/completion-rehearsal-6a2fa9a2.json)

## 历史交接

# OPS-036 模块同步历史修复交接

Issue #357，分支 `chore/OPS-036-history-isolation`，实际基线 `1fdd58dcc399fb7b5fabad2fe9148eb581fffac8`。用 `git rev-parse --verify HEAD` 固定实现候选。协调、实施与集成为 /root，独立审查为 /root/independent_review。沿用 Program Plan v1、Task Spec v2、Active Work v1 和集成顺序 28，原租约至 2026-12-04T20:46:43Z。共享写入为空。

## 范围

- `scripts/check-program-plan-history.py`
- `tests/governance/test_program_plan_history.py`
- `specs/coordination/active-work.yaml`
- `specs/tasks/OPS-036.md`
- `evidence/OPS-036/handoff.md`
- `evidence/OPS-036/test-results/history-isolation-implementation-regression-v1.json`

在真实合入上继续核对第一父边。在同行分支遇到从实际主线原样重放的合并时，按已验入分支的上下文核对剩余改动。保留对较早本地边的检查，包括本地写入后恢复。同行早于本任务登记且没有触及其保护内容的边继续走一般历史校验。当前登记、原授权记录、已发布证据、原 POC 合同与其他任务保持。

## 本轮检查

`python -m pytest -q tests/governance/test_program_plan_history.py -k foundation_postclaim --tb=short` 退出 0，26 项通过。用例覆盖干净主线同步、合并夹带本地修改、真实写入后恢复及同伴定义变化。[固定代码和回归结果](test-results/history-isolation-implementation-regression-v1.json) · [实际准入 CI #1259](https://github.com/ElectricDogCN/Guize/actions/runs/46429077623)

专用容器以原失败结项源 `0897a7f356fc5792a1d0b14c69946b95c0fcc3ac` 和实际基线 `74ae45f824395362464d97b6a3503d66d842df10` 复验原历史门禁，退出 0。新脚本只注入隔离检出，未合入旧候选。原失败与日志摘要沿用固定证据。正式候选继续用完整官方源 CI、独立终审、普通合入及实际主线复验，之后再更新原结项 PR。保留第一轮原有测试及 30 分钟上限。未合入可回修当前两条代码，合入后走正常前向修订。

## 历史交接

# OPS-036 模块同步历史准入交接

Issue #357，分支 `chore/OPS-036-history-isolation`，目标 `74ae45f824395362464d97b6a3503d66d842df10`，用 `git rev-parse HEAD` 固定候选。协调、实现和集成为 /root，独立审查为 /root/independent_review，集成顺序 28。沿用 Program Plan v1、Task Spec v2、Active Work v1 和原租约。共享写入为空。

范围为 Active Work、Task、本交接和 [固定登记意图](history-isolation-intent-v1.json)，共四条元数据路径。当前拒绝来自已验同行分支的正常源码同步，修复须拒绝未经认证的来源、冲突覆盖和真实本地写入，包含先写后恢复的情况。

执行 Task Spec 本轮命令，逐项校验退出码。独立终审与完整官方源 CI 通过后正常合入并复验实际主线。登记失败时仅回修这四条元数据。后续按当前原生范围实施和正常结项。两条 POC 合同在结项后通过独立任务办理前瞻准入。

## 本轮改动与检查

- `evidence/OPS-036/handoff.md`
- `evidence/OPS-036/history-isolation-intent-v1.json`
- `specs/coordination/active-work.yaml`
- `specs/tasks/OPS-036.md`

专用容器在正常 Git 配置下检查固定准入基础源 `897eab3ff8a1fd90e9b09e1138fe30010b06a400`，与本候选比较仅补充本交接。23 条原件通过逐项复算，清单 SHA-256 `5dad30458c264795efc32d14ab8a552b6779581d5a450bef822afb51167ef3b9`，独立静态预审 SHA-256 `0619cfec0fe0a5908eddc3f3cb509adeea4c43e544ec330c5517232d51782e0d`。下列各命令按该固定源和列明基线可复验。

- `python3 scripts/check-task-file.py --task OPS-036`，退出 0，日志 SHA-256 `90e6c2d8658259650d79c26b3877f94e63e3dfa8bde3eb2e4bf0c5c9c068dde9`。
- `python3 scripts/check-evidence.py --task OPS-036`，退出 0，日志 SHA-256 `680fa05fb342976f2b13e0d97de190aca84ad667583e26bf978120f0d0660afe`。
- `python3 scripts/run-task-scope-gate.py --task OPS-036 --base 74ae45f824395362464d97b6a3503d66d842df10`，退出 0，日志 SHA-256 `f460dd8027a7d7afce1bf4a338acbc53dbf1bb7144479891640a9283138f8cb3`。
- `python3 scripts/check-program-plan-integrity.py --base-ref 74ae45f824395362464d97b6a3503d66d842df10`，退出 0，日志 SHA-256 `e42262b0bad6f06f4c1c6f26003344ce91992fd62c382113bf64cac684c7bb8c`。
- `git diff --check 74ae45f824395362464d97b6a3503d66d842df10...HEAD`，退出 0，日志 SHA-256 `3613069f286f561a44bddb6d7813724bbaa4688a9898ec96dd55c457ad2b68b8`。
- `python3 scripts/check-schemas.py`，退出 0，日志 SHA-256 `de5c1032251a5ff2550723aa8678b592e2db55b25f12305d239ea72e44d274d6`。
- `python3 scripts/check-program-plan-transitions.py --base-ref 74ae45f824395362464d97b6a3503d66d842df10 --head-ref HEAD --task OPS-036 --branch-name chore/OPS-036-history-isolation`，退出 0，日志 SHA-256 `3b620973b8c4dd95509411d0043ef86d9da17cb4fd51ce48872784434f67c807`。
- `python3 scripts/run-program-lifecycle-gate.py --base-ref 74ae45f824395362464d97b6a3503d66d842df10 --head-ref HEAD --task OPS-036 --branch-name chore/OPS-036-history-isolation`，退出 0，日志 SHA-256 `991d586ca741c0d8cbfd7ab387f1d5243cea7d804f1913a1a1157a00a069d054`。
- `python3 scripts/run-agent-coordination-gate.py --base-ref 74ae45f824395362464d97b6a3503d66d842df10 --head-ref HEAD --task OPS-036 --branch-name chore/OPS-036-history-isolation`，退出 0，日志 SHA-256 `754e89f1101fdfbbf42d87982e4f85b3b0bef878f4437a23a2b830bc32c4d05b`。
- `python3 scripts/check-program-plan-history.py --base-ref 74ae45f824395362464d97b6a3503d66d842df10 --head-ref HEAD --task OPS-036 --branch-name chore/OPS-036-history-isolation`，退出 0，日志 SHA-256 `a677ede9b52166e845ce33721d661b87333e71222a291c290bd2e5d8c5bc1555`。
- `python3 scripts/check-program-plan-finalization.py --base-ref 74ae45f824395362464d97b6a3503d66d842df10 --head-ref HEAD --task OPS-036`，退出 0，日志 SHA-256 `a69719b7540dbe20e4fe70c50c2d4f03a829806634e380cd06613c1fd59888a6`。

正式候选依次接受完整官方源 CI、独立终审、普通合入和实际主线完整 CI。未合入时继续在所列四条元数据内回修。实际受验登记后才允许在两个登记路径实施，完成后走同一范围的正常结项。已合入修订按前向流程处理。

## 历史交接

# OPS-036 恢复原 POC 合同范围

## 当前身份

OPS-036 对应 [#357](https://github.com/ElectricDogCN/Guize/issues/357)，维护决定见 [#359](https://github.com/ElectricDogCN/Guize/issues/359)。本阶段以受验的维护实施实际主线 `21af237661396b716364c0ba29b177105c916e70` 为基线，工作分支为 `chore/OPS-036-ci-maintenance-close`。用 `git rev-parse --verify HEAD` 固定恢复源，用同一 SHA 核对 PR、官方检查及审查结论。

协调、实施与集成人为 `/root`，独立审查人为 `/root/independent_review`。仍为 integration 和 integrator，集成顺序 28，租约为 `2026-11-27T20:46:43Z` 至 `2026-12-04T20:46:43Z`。Task Spec、Program Plan、Active Work 的版本分别为 2、1、1。共享写入为空。

## 本次变更与范围

- `specs/coordination/active-work.yaml` 仅将本任务的基线、工作分支和独占范围切回原合同边界。
- `specs/tasks/OPS-036.md` 与 Registry 同步，并绑定阶段检查与结项顺序。
- `evidence/OPS-036/handoff.md` 保存固定实施身份、检查证据及范围恢复交接。

恢复为 `specs/poc/check_program.py` 与 `specs/poc/test_program.py`。这两个文件的 Git 对象、[原资格证明](source-qualification-recovery-v1/proof.json)、[固定意图](ci-maintenance-intent-v1.json) 和两条 POC 登记均按原件核对。实际恢复 PR 只涉及上述三份元数据文件。

## 检查记录

维护实施 [#368](https://github.com/ElectricDogCN/Guize/pull/368) 的精确源 `2ef934b47fe34151bcfef51f6fd3e33e59f1a638` 及合入主线 `21af237661396b716364c0ba29b177105c916e70` 均独立接受。完整官方运行保留 1,109 项与原 1,105 和 1,078 项，保持每作业 30 分钟上限。实际终验回执 SHA-256 为 `6a847c86360da7fbce01b81711794a9040849ef57d3b3f7329dfa36be6b2540a`。[实施源 CI #1252](https://github.com/ElectricDogCN/Guize/actions/runs/46403453990) · [实际主线 CI #1253](https://github.com/ElectricDogCN/Guize/actions/runs/46406669221)

隔离 Git 预演 `94f41d28263529b97d62c77ded94d9570a81df71` 的 Task、Evidence、Integrity、Scope、Transitions、Lifecycle、Coordination、History 八项退出 0，原件清单 SHA-256 为 `4d400c03e8180a16e5b65f32d594cdcc5d82d3ce5c4f08589419a1e7d2b16068`。在真实主线 `21af2376` 用默认 Git 配置的隔离容器核对维护历史，精确得到登记和实施两个实际主线节点，回执 SHA-256 为 `214bcc54466724bdbc9ba5adc5612e16e012b3fa98b8003cd9a21a0e16c039ba`。本次恢复以 Task Spec 的命令和同头完整官方检查重新验收。

初次结项预演因容器注入自定义 Git 配置变量被不可变视图检查拒绝。改用正常配置位置后，等价的新候选和保留原结项分支的父链预演均通过完整历史校验。预演结果仅用于选择实际结项路径。

## 下一步与回滚

独立审查人核对实际工作分支的三条元数据及完整源 CI。集成人使用固定头普通合入并复验实际主线。恢复未验收时保留七路径维护登记。恢复主线独立接受后，以实际维护实施、原 POC 资格证明和真实 Issue #357 状态继续更新 [结项 PR #365](https://github.com/ElectricDogCN/Guize/pull/365)，复验其正式源与实际主线，再释放登记和清理结束分支。

## 历史交接

# OPS-036 CI 维护实施交接

## 当前身份

任务 OPS-036 对应 [#357](https://github.com/ElectricDogCN/Guize/issues/357)，维护决定由 [#359](https://github.com/ElectricDogCN/Guize/issues/359) 跟踪。实际登记主线为 `cca60402e4e0082a22ecea66668b06e224669d66`，工作分支 `chore/OPS-036-ci-maintenance`。用 `git rev-parse --verify HEAD` 固定实施提交，并用该 SHA 核对 PR 与官方 CI。登记与实施使用 Task Spec v2、Program Plan v1 和 Active Work v1。

协调、实施、集成人为 `/root`，独立审核人为 `/root/independent_review`。本阶段保持 integration 和 integrator，集成顺序 28。租约为 `2026-11-27T20:46:43Z` 到 `2026-12-04T20:46:43Z`。无共享写入路径。两条 POC 保有各自登记。

## 实际变更

- `.github/workflows/governance-gate.yml` 在既有实时 Issue 查验步骤提供只读认证。
- `scripts/check-program-plan-history.py` 用固定对象省去两处稠密物化，并核对已接受主线同步的真实父链及合并树。
- `AGENTS.md`、`scripts/poc-contract-repair-admission.py` 绑定临时维护历史和独立恢复条件。
- `tests/governance/test_poc_contract_repair_admission.py`、`tests/governance/test_program_lifecycle_guards.py`、`tests/governance/test_program_plan_history.py` 覆盖原始检出回退、正式 Issue 查询、真实历史同步和正常恢复。
- `evidence/OPS-036/handoff.md`、`specs/coordination/active-work.yaml`、`specs/tasks/OPS-036.md` 记录本阶段身份、基线和交接。

## 验证与原件

正式登记的源检查和实际主线复验已独立接受。登记源为 `b310b8beeed768d30e87b9bb719ef0c4cf9a1986`，两轮保留原 1,105 项测试和其中 1,078 项原始清单。实际主线终验回执 SHA-256 为 `b063608dd5d61effe4e16594bcfba314be4611957acc20782265dd955d343a28`。[独立登记 PR #367](https://github.com/ElectricDogCN/Guize/pull/367) · [实际主线 #1251](https://github.com/ElectricDogCN/Guize/actions/runs/46398734074)

在固定登记预览上，私有实施预演 `f6dfe471b8e3505febfb5d415fad368f5884466a` 的 Task、Evidence、Integrity、Scope、Transitions、Lifecycle、Coordination、History 八项退出 0，原始结果清单 SHA-256 为 `d57c3ce8c9aa5ce426a873a177149bfa764db72700fbe9774253e149654d2123`。后续预演 `40068166c0fcfb0d5f247afb11d3e7a7875298d3` 含本提交七份相同代码对象，运行下列命令均退出 0。恢复专项输出 SHA-256 为 `8f5d0c844ac08fa9dbf909e1e81c5431af8d62b5d507a54b40b5d10de71a6b87`。

```bash
python -m pytest -q tests/governance/test_poc_contract_repair_admission.py::TestSourceCiMaintenanceAdmission::test_source_ci_maintenance_restores_scope_only_after_canonical_repair
python -m pytest -q tests/governance/test_ci_parallel_execution.py::test_workflow_preserves_full_selection_and_explicit_file_workers tests/governance/test_program_lifecycle_guards.py::TestProgramLifecycleGuards::test_lifecycle_guard_is_mandatory_in_workflow_and_make
```

原 312 项受影响文件测试 ID 全部保留，新增四项。实际实施提交使用 Task Spec 中的命令和 GitHub 完整测试分片复验。原失败 [#1247](https://github.com/ElectricDogCN/Guize/actions/runs/46367238180/attempts/2) 保留，其固定预览还用于专用容器的历史与查询成本对照。两条 POC 合同文件及 [原资格证明](source-qualification-recovery-v1/proof.json) 保持在登记原有身份下。恢复原范围的预演 `94f41d28263529b97d62c77ded94d9570a81df71` 原件摘要为 `4d400c03e8180a16e5b65f32d594cdcc5d82d3ce5c4f08589419a1e7d2b16068`，实际恢复独立受验。

## 集成与回滚

实施独立审核精确源及 GitHub 合并预览，要求所有官方作业成功、保留原测试清单及新增回归，每项作业在 30 分钟内。集成人只合并固定头，随后复验实际主线。实施验证失败时保留原日志，按具体故障回修同范围。已进入实际主线的实施若需回退，使用正式前向治理变更和完整检查。实施实际主线受验后，集成人另提交 Registry、Task、Handoff 三路径独立恢复，核对原两条合同路径和完成条件后再办理 Completion。原权威与时限见 [固定意图](ci-maintenance-intent-v1.json)。

## 历史交接

# OPS-036 临时 CI 维护登记交接

## 当前身份

OPS-036 绑定 [#357](https://github.com/ElectricDogCN/Guize/issues/357)，CI 维护由 [#359](https://github.com/ElectricDogCN/Guize/issues/359) 跟踪。目标主线为 `a1c498e54d4079a02870ce39ffef9064455dd7fe`，工作分支 `chore/OPS-036-ci-maintenance-admission`。用 `git rev-parse --verify HEAD` 读取提交身份，以该 SHA 核对审查和官方检查。

协调、实施、集成人均为 `/root`，独立审核人为 `/root/independent_review`。本阶段为 integration，角色为 integrator，集成组内顺序 28。租约为 `2026-11-27T20:46:43Z` 到 `2026-12-04T20:46:43Z`。使用 Task Spec v2、Program Plan v1、Active Work v1。两条在用 POC 保留各自租约。

## 本次文件

- `evidence/OPS-036/ci-maintenance-intent-v1.json`
- `evidence/OPS-036/handoff.md`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/tasks/OPS-036.md`

## 维护阶段独占范围

- `.github/workflows/governance-gate.yml`
- `AGENTS.md`
- `scripts/check-program-plan-history.py`
- `scripts/poc-contract-repair-admission.py`
- `tests/governance/test_poc_contract_repair_admission.py`
- `tests/governance/test_program_lifecycle_guards.py`
- `tests/governance/test_program_plan_history.py`

共享写入为空。两条 POC 合同路径的写入暂停，原 POC 实施、解冻、原批准与原件由 [固定意图](ci-maintenance-intent-v1.json) 中的 Git 对象身份和 [恢复证明](source-qualification-recovery-v1/proof.json) 追溯。

## 命令与证据

登记预演 `5af0c15d53b0cb78b8440226af88c7bbb946bf82` 的原生命令及退出码如下。原件及清单归档在该提交对应的项目交付证据，清单 SHA-256 为 `0b01039c5b1a94547747af81b3c9d8787c64a23edb8f8c1917c9835adfc9dab3`。此交接补充只涉及本文件。最终提交的官方结果通过 PR 的同头检查回读。

```bash
python3 scripts/check-task-file.py --task OPS-036  # 退出 0
python3 scripts/check-evidence.py --task OPS-036  # 退出 0
python3 scripts/check-program-plan-integrity.py --base-ref a1c498e54d4079a02870ce39ffef9064455dd7fe  # 退出 0
python3 scripts/run-task-scope-gate.py --task OPS-036 --base a1c498e54d4079a02870ce39ffef9064455dd7fe  # 退出 0
python3 scripts/check-program-plan-transitions.py --base-ref a1c498e54d4079a02870ce39ffef9064455dd7fe --head-ref 5af0c15d53b0cb78b8440226af88c7bbb946bf82 --task OPS-036 --branch-name chore/OPS-036-ci-maintenance-admission  # 退出 0
python3 scripts/run-program-lifecycle-gate.py --base-ref a1c498e54d4079a02870ce39ffef9064455dd7fe --head-ref 5af0c15d53b0cb78b8440226af88c7bbb946bf82 --task OPS-036 --branch-name chore/OPS-036-ci-maintenance-admission  # 退出 0
python3 scripts/run-agent-coordination-gate.py --base-ref a1c498e54d4079a02870ce39ffef9064455dd7fe --head-ref 5af0c15d53b0cb78b8440226af88c7bbb946bf82 --task OPS-036 --branch-name chore/OPS-036-ci-maintenance-admission  # 退出 0
python3 scripts/check-program-plan-history.py --base-ref a1c498e54d4079a02870ce39ffef9064455dd7fe --head-ref 5af0c15d53b0cb78b8440226af88c7bbb946bf82 --task OPS-036 --branch-name chore/OPS-036-ci-maintenance-admission  # 退出 0
```

[结项 CI #1247](https://github.com/ElectricDogCN/Guize/actions/runs/46367238180/attempts/2) 已记录历史超时和 Issue API 限流。登记阶段尚未实施这两项修复。

## 集成与回滚

独立审核人先按精确头核定五条登记路径和完整官方源 CI。通过后集成人普通合入，复验实际主线。实施人从受验主线承接七条治理路径，保持原 1,105 项、原 1,078 项覆盖和每作业 30 分钟上限。实施的独立审查、完整官方源与实际主线 CI 通过后，先用独立元数据修订恢复原范围，再提交正常结项。已合入的登记使用下一次受审元数据修订恢复范围。

## 历史交接

# OPS-036 正常 Review 交接

本阶段以解冻后的实际主线 `13a924bc0e6feb66fc3ac8373a4cbf3bf7a7ee29` 为基线，分支为 `chore/OPS-036-normal-review`。/root/independent_review 负责独立审查，/root 负责协调、实施交接和集成。原租约有效至 `2026-12-04T20:46:43Z`，集成顺序 28。

实施 [PR #361](https://github.com/ElectricDogCN/Guize/pull/361) 已普通合入 `dccd9524e9e72213a83e30522e69a9b52af43ed8`。实际主线的两项资格复验已逐路径核对原件。证据经 [归档 #362](https://github.com/ElectricDogCN/Guize/pull/362) 保存。解冻 [PR #363](https://github.com/ElectricDogCN/Guize/pull/363) 的 [实际主线 CI #1244](https://github.com/ElectricDogCN/Guize/actions/runs/46357428921) 确认五项官方作业与 1,105 个用例全部通过，原 1,078 项保留，最长作业 912 秒。三项实际主线原生控制及独立终验均通过。[解冻终验摘要](accepted-thaw-main-13a924bc/acceptance.json) · [独立解冻终验原件](accepted-thaw-main-13a924bc/independent-review.original.json)

Program、Task 与 Active Work 的本任务条目进入 Review。核对 [实际主线证据](source-qualification-recovery-v1/proof.json)、现行范围及完整官方 CI 后记录同头独立审查，普通合入并复验实际 Review 主线。实际 Review 验收后以 completed 关闭 #357，再另行提交正常 Completion。

## 历史 GZ-021 独立解冻交接

本阶段从实际归档主线 `7e1c679c865797ec78aa98500d8e33c485ab41fa` 开始，工作分支为 `chore/OPS-036-gz021-thaw`。/root 负责协调、实现和集成，/root/independent_review 独立审查。租约有效至 `2026-12-04T20:46:43Z`。实际来源及范围见 [归档 #362](https://github.com/ElectricDogCN/Guize/pull/362) 和 [主线官方 CI #1242](https://github.com/ElectricDogCN/Guize/actions/runs/46353018084)。

本阶段的四条变更路径为 Program Plan、Active Work、OPS-036 Task Spec 与本交接。Program 执行状态恢复为 active，OPS-036 自身登记和 Task 的基线与分支对齐实际归档主线。原冻结事件记录保留，已归档的 [恢复证明](source-qualification-recovery-v1/proof.json) 仍绑定实际祖先 `666326c13a28fed63cbdf92560644e4856addbf3`、五项原生命令及逐项核对的 JUnit。

使用 Task Spec 中指定的实际基线做定向预检。完整官方源 CI 和同头独立审查通过后普通合入，随后复验实际解冻主线。实际主线接受后，OPS-036 进入独立 Review 与正常 Completion。

## 历史实际主线恢复归档交接

归档 PR #362 的官方运行 #1240 发现 OPS-036 的任务登记仍绑定旧基线。固定提交 `666326c13a28fed63cbdf92560644e4856addbf3` 将登记和 Task Spec 对齐实际目标 `dccd9524e9e72213a83e30522e69a9b52af43ed8`。五项原生命令在固定刷新提交上退出 0，两套完整运行各通过 1,105 项。此提交归档刷新证明与原始日志，刷新提交之后的变化仅限本任务 Evidence。先前实际主线的证明和两项 POC 的原件资格回执继续归属原版本。[官方运行 #1240](https://github.com/ElectricDogCN/Guize/actions/runs/46345656592) · [归档恢复证明](source-qualification-recovery-v1/proof.json)

跟踪 Issue #357。归档工作分支为 `chore/OPS-036-poc-source-qualification`，父提交为实际冻结主线 `dccd9524e9e72213a83e30522e69a9b52af43ed8`。PR #361 的受审源码为 `982a522bb3a548fd12040ed3f3c3b171d32c935e`，实际合入树为 `9a282799da39258bcc1981f0e8bbc493590991a6`。归档候选的完整 SHA 用 `git rev-parse HEAD` 核对。

/root 负责协调、实现和集成，/root/independent_review 独立审查。租约有效至 `2026-12-04T20:46:43Z`。使用 Program Plan v1、Task Spec v2 和 Active Work v1。集成组 `poc-source-dependency-admission`，顺序 28。共享写入范围为空。归档阶段的变更路径见 [范围](changed-files.md#实际主线恢复归档)。

受审源码的 239 项直接回归通过。源码和实际主线的完整官方 CI 各通过 1,105 项。实际主线的五项原生命令和两项 `local-v1` 固定原件资格复验均通过。Git 主线仍记录 GZ-021 的冻结事件。[源码 CI #1238](https://github.com/ElectricDogCN/Guize/actions/runs/46097704827) · [实际主线 CI #1239](https://github.com/ElectricDogCN/Guize/actions/runs/46100331131) · [实际主线证明](source-qualification-recovery-v1/proof-dccd9524.json) · [验证结果](test-results/README.md)

先核对归档候选的完整官方 CI 和同头独立审查，普通合入后复验实际归档主线。另以仅元数据的变更办理解冻，随后完成正常 Review 与 Completion。需要回退归档时采用普通前向证据修订。

## 历史初始实施交接

跟踪 Issue #357，分支 `chore/OPS-036-poc-source-qualification`，实际冻结基线 `a2034ef16893ac46b497a62192e6998dc334f5d6`。已验证的代码源为 `9b07bc385e455bd5203d430f65b33e8a4104e062`，树为 `b83f61ac037d0b532e4a1adb69c3e9efd7c4d061`。当前候选提交以 `git rev-parse HEAD` 为准。

/root 负责协调、实现和集成，/root/independent_review 独立审查。租约有效至 `2026-12-04T20:46:43Z`。集成组 `poc-source-dependency-admission`，顺序 28。使用 Program Plan v1、Task Spec v2 和 Active Work v1。测试命令及退出状态见 [命令](commands.txt) 和 [结果](test-results/README.md)。共享写入范围为空。

实际 [变更范围](changed-files.md) 包含自身激活、验收证据和已登记的两条代码路径。完整 POC 测试 236 项、原生控制及两个固定历史 profile 通过。早期仅含 LFS 指针的副本出现基线失败，完整验证使用原件装载后的检出。Task 说明已更正两条路径的写法和实施检查基线，两个更正单独留证。实际冻结的恢复和解冻按正式独立阶段办理。

独立审查人核对最新固定候选和本地证据，再由集成人提交完整官方 CI。合入后复验实际主线。尚在分支中的实施可撤回，已合入阶段使用独立受审的前向修订。

## 历史冻结和登记交接

# OPS-036 GZ-021 冻结交接

Issue #357，当前分支 `chore/OPS-036-poc-source-qualification`，冻结基线 `384416035cfe2b244321f82a7893c1f03684bff1`。用 `git rev-parse HEAD` 读取本候选的完整 SHA。/root 协调、实现及集成，/root/independent_review 独立审查。

OPS-036 冻结候选以实际受验登记 `384416035cfe2b244321f82a7893c1f03684bff1` 为基线，保留 reserved/coordinator、两条独占范围、原身份和租约，也保留两条活动 POC。冻结本身只写治理元数据与自身证据。 租约自 2026-11-27T20:46:43Z 至 2026-12-04T20:46:43Z。集成组 `poc-source-dependency-admission`，顺序 28。使用 Program Plan v1、Task Spec v2、Active Work v1。共享写入范围为空。

本次[范围](changed-files.md)和[命令及原登记退出码](commands.txt)可复查，当前冻结 CI 待运行。未合入候选可撤回，实际冻结后通过受审验证及独立解冻恢复。

先完成固定源全官方 1,105 项与同头独审，再普通合入、复验实际冻结主线与独立终验。之后先正常激活，再修改声明的两个文件。验证通过后另行提交冻结主线回执和解冻。

## 历史登记交接

# OPS-036

当前为 OPS-036 登记，Issue #357，分支 `chore/OPS-036-poc-source-qualification`，基线 `f132bb93ac03ba39af9b991e9f147e9075031e05`。使用 `git rev-parse HEAD` 核对固定源。

租约 2026-11-27T20:46:43Z 至 2026-12-04T20:46:43Z。集成组 `poc-source-dependency-admission`，顺序 28。使用 Program Plan v1、Task Spec v2、Active Work v1。/root 负责协调、实现与集成，/root/independent_review 独立审查。

本次只改 [19 条登记路径](changed-files.md)。两条后继范围及五个保护对象在 [登记上下文](reservation-context.json) 中固定，测试入口见 [命令](commands.txt)。

先执行固定源完整官方 1,105 项并独立终审，再普通合入和执行完整实际主线终验。登记实际受验后另行办理正式冻结，实际修订验证和受审解冻各自留证。

共享写入范围为空。预提交任务检查已通过。原校验器在实际旧上下文中仍拒绝两项 POC，登记阶段没有获得修订后的资格。未合入登记可撤回，实际合入后按普通前向修订处理。

## 历史侧分支修订交接

固定代码源 `aaf569f4923ec117cab8110ae65585ae2eddcf19`，树 `5e411a13eb5bde0593285d1a353bcb1e13a2a747`。发布候选通过 `git rev-parse HEAD` 确认，累积 [路径](changed-files.md)，使用既有契约版本和实际基线 `a2034ef16893ac46b497a62192e6998dc334f5d6`。现行租约、独立审查角色和集成顺序沿用上述实施交接。

先独立审查本回执与最终候选，再发布原分支到 PR #361，按完整官方 CI 和独立同头终审办理。原 #1236 在其固定源码通过，侧分支历史问题使该源码未获合并批准。当前修订的命令、退出状态和回滚入手点见 [命令](commands.txt) 及 [回执](source-qualification-recovery-v1/side-history-source-verification.json)。
