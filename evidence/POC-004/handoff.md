# POC-004 第 80 轮登记交接

Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)。登记分支 `chore/POC-004-r80-reservation`，工作分支 `chore/POC-004-r80-local-storage`，实际基线 `803a57b046a08a84fdcc3dbd1da49ae580a4372f`。候选阶段为 `reserved/coordinator`。Coordinator、Implementer、Integrator 为 /root，Reviewer 为 /root/gz022_planning_independent_review。依赖 GZ-010，消费 POC-PROTOCOL-V1，集成组 `poc-results`、顺序 1。

本次提交包含 Program Plan、Active Work、Task Spec、本交接和[登记及证据盘点](round-80-reservation.md)。现有等待检查点继续作为恢复依据。精确提交、官方作业、退出结果和审批绑定登记 PR。审查者核对本轮登记三处、两条原检查点、租约与原证据。合入前可撤回候选。

候选经独立审查、人工批准与完整官方 CI 后方可合入。实际主线通过完整官方 CI 后，Coordinator 从实际主线另提激活变更。激活接受后，Implementer 优先复验固定联合实测及已结项 M1 原件，再为缺项准备可复跑脚本和前瞻签核。现场结束后停止实验专属进程、卸载限额卷、核对临时样本目录和数据库清理并附回执。

<details>
<summary>历史交接</summary>

# POC-004 恢复登记交接

Task POC-004，Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)，分支 `chore/POC-004-local-openlist-validation`，实际基线 `e361fb8334493ae66ae016b83d05fe979557cb5c`。当前阶段为 `reserved/coordinator`，允许范围及共享写入见 [Task Spec](../../specs/tasks/POC-004.md)。Coordinator、Implementer、Integrator 为 /root，Reviewer 为 /root/gz022_planning_independent_review。依赖 GZ-010，继续消费 POC-PROTOCOL-V1。

[本轮准确文件清单](changed-files.md) 记录七条自身路径。[命令和退出](commands.txt)及[可恢复前置与复验](test-results/resume-from-accepted-archive-validator.json)含 OPS-050 实际结项独立签收原文、其完整官方库存、11 项实际原生检查命令与输出，以及首版恢复源准确 13 项和预览原件。首版 `ebb42393b6e4534e3fb25598fb93fc47cf8cf304` 的检查通过，独立预审指出交接原件应可从 Git 恢复，随后只补自身交接。修订版自身准确复验继续由对应 PR 绑定。

Coordinator 在登记实际主线通过完整官方 CI 和独立签收后，从该实际主线刷新本任务基线、进入 `in_progress/implementer`，再以等待检查点绑定的固定实测原件准备正式本地归档。使用既有批准、17 项固定指标及 130 个公开投影引用。若登记本身的源或实际复验失败，保留相应准确失败并按正常状态转换返修。

<details>
<summary>首版恢复交接</summary>

# POC-004 恢复登记交接

Task POC-004，Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)，分支 `chore/POC-004-local-openlist-validation`，基线 `e361fb8334493ae66ae016b83d05fe979557cb5c`。当前为 `reserved/coordinator`，仅恢复原声明范围与本任务的租约。Coordinator、Implementer、Integrator 为 /root，Reviewer 为 /root/gz022_planning_independent_review。依赖 GZ-010，继续消费 POC-PROTOCOL-V1。

OPS-050 的校验器已独立结项。[结项 PR #506](https://github.com/ElectricDogCN/Guize/pull/506) 与[实际 CI #1497](https://github.com/ElectricDogCN/Guize/actions/runs/47483970669) 均完成。保留 [等待检查点](wait-checkpoints/975352361c3d094437153f07d3642b342aac56a1.json) 和[复用原件记录](test-results/resume-from-accepted-archive-validator.json)。原合成样本的 130 个公开投影制品引用与 17 项测试原指标沿用。正式归档仍须以实际已验收的登记和启用为起点。

Reviewer 核对原任务角色、声明、租约、实际状态和保留的等待检查点，完整官方源通过后准同头普通合入。Integrator 复验实际主线和完整官方 CI。实际登记受验后，按原任务边界启用并办归档。若登记验收失败，保留候选及失败输出，从真实主线修正或撤回新登记。

## 原交接

# POC-004 正常激活交接

Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)。准确基线 `a14a04acb7beb49cd3777e6a8c5cfb791daebabb`，工作分支 `chore/POC-004-local-openlist-validation`，阶段 `in_progress/implementer`。独立审核人为 /root/gz022_planning_independent_review，使用原登记的共享、独占范围与租约。

受验 [登记 PR #490](https://github.com/ElectricDogCN/Guize/pull/490) 和 [实际源 CI](https://github.com/ElectricDogCN/Guize/actions/runs/47381881063) 的独立结论、库存和 11 项原始输出见 [登记原件](activation/actual-reservation-acceptance.json)。本轮八条路径列于[清单](changed-files.md)， [命令](commands.txt)和[验证索引](test-results/README.md)记录当前入口。

## 下一阶段

先复核准确源与实际主线的完整 CI 和独立审查，再准备样本、资源、观察器的前瞻批准。本轮只推进任务角色。联合测量须在其固定窗口内执行，并绑定同一合成输入、OpenList 构建、容量配置和数据库初态。

## 撤回与返修

合入前保留准确候选和原命令，按实际审查修订。合入后若需返修，在当前主线上恢复准确登记状态，保留原实验与审批记录并重新核验准确主线。

## 历史交接

# POC-004 本地 OpenList 验收交接

Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)。本轮为 `reserved/coordinator`，基线 `c423119488b68d6e4c017a3c05262c519cc0f357`，登记分支 `chore/POC-004-local-openlist-validation-reservation`，工作分支 `chore/POC-004-local-openlist-validation`。独立审核人为 /root/gz022_planning_independent_review，租约以 Task Spec 和 Registry 为准。

工作依赖已完成的 GZ-010。现有 POC-004 计划只读使用，采用 `RES-OPENLIST-LOCAL`、`SAMPLE-STORAGE-FIXTURE` 和 `local-v1`。先在正式批准中绑定一份合成样本、OpenList 固定构建、数据库初态、限额和采集器。接续在同一隔离窗口采集 17 项观测，保留命令、原输出、容量和进程记录。已有分量回执用于准备采集器。范围和实际文件见 [清单](changed-files.md)。

## 下一阶段

Reviewer 核对准确源、登记、完整 CI 和原证据边界。Integrator 按准确头普通合入并复验实际主线。实际登记受验后，Implementer 准备前瞻批准样本和独立执行配置，经对应审查后才采集联合窗口。

## 撤回与返修

合入前按审核结果修订或撤回当前候选。合入后按正常生命周期取消自身登记或在新基线上修订，保留原批准、失败和测量记录，恢复后复验准确源和实际主线。

</details>

</details>
