# OPS-038 正常结项交接

Status: COMPLETED

Owner 为 ElectricDogCN，协调、实施和集成为 /root，审查为 /root/independent_review。结项候选角色为 integrator，Issue #383 实际已关闭。分支 chore/OPS-038-normal-completion，实际基线 52637f4f3b244e50e500e853862304452452a55c，使用 Task Spec v2、Program Plan v1 和 Active Work v1。Foundation 顺序 30，协调组 wait-lease-release，共享范围为空；本任务的历史租约自 2026-11-30T22:31:30Z 至 2026-12-07T22:31:30Z。消费 Program Plan、Task Spec 和 Active Work 登记契约。

实施合入 473e7d1b74e72828ccc187738e0af9e7f7c45a3d，发起审查时以 git rev-parse HEAD 固定结项候选。[当前逐路径清单](changed-files.md#当前结项) · [结项依据与实际命令](review-main-52637f4f/acceptance.json) · [原生结果](review-main-52637f4f/native/SHA256SUMS)

独立审查核对固定源、真实议题和完整官方 CI 后办理正常合入。实际结项通过官方 CI 与独立验证后，按固定远端头清理两条结束分支。若源验收受阻，保留原证据并修订结项候选，核对真实议题和实际登记状态后再推进。实际结项复验出现差异时，按新的正式治理修订处理，并保留结项记录和原件。

## 以前阶段的交接记录

# OPS-038 正常审查交接

当前 Program 和 Task 为 review，活动角色 reviewer。Owner 为 ElectricDogCN，协调、实施、集成为 /root，独立审查为 /root/independent_review。登记租约自 2026-11-30T22:31:30Z 至 2026-12-07T22:31:30Z。Foundation 集成顺序为 30，协调组 `wait-lease-release`，共享范围为空。采用 Task Spec v2、Program Plan v1 和 Active Work v1，消费三个对应登记契约。

工作分支 `chore/OPS-038-wait-lease-release`，实际 Review 基线 `473e7d1b74e72828ccc187738e0af9e7f7c45a3d`。发起审查时以 `git rev-parse HEAD` 固定当前 Review 候选。本次仅含自身三份生命周期元数据和实施复验证据。[本次逐路径台账](changed-files.md#当前正式审查)

[#387 实施](https://github.com/ElectricDogCN/Guize/pull/387) 的完整源和实际主线检查通过。等待检查点、租约释放与恢复以及冻结中的取消已逐项验收。[实际实施验收](implementation-main-473e7d1b/acceptance.json) · [独立验收原件](implementation-main-473e7d1b/independent-review.original.json)

当前 Review 按固定源头运行完整官方 CI 和独立审查，普通合入后复验实际 Review。通过后关闭 Issue #383，提交独立 Completion 记录并释放 OPS-038 自身登记。实际 Completion 通过完整官方 CI 和独立终验后，按固定远端头清理结束分支。若 Review 源验收受阻，保留原记录并从实际目标基线修订。已合入后需要暂停时走正式 review 到 blocked 转换，保持 Foundation 租约及已验原件。

## 以前阶段的交接记录

# OPS-038 登记交接

## 当前实施

实际实施基线 `9816953253c86eed657f3817d774871c006ce6fd`，固定修订 `a28ca623619909fd7cf39389c6b9872e6f8baa2f`。任务为 in_progress，活动角色 implementer，沿用已登记的十条独占路径。修订处理 #387 首轮审查发现的无租约取消路径。原等待检查点、角色、同伴登记和结项台账均保留。专用 Linux 原生及定向测试和独立技术复评通过。最终源头继续经过完整官方 CI 和独立审查，实际主线通过复验后进入正常 Review。[修订验证与原件](wait-cancellation-implementation/README.md) · [当前逐路径台账](changed-files.md#当前实施)

## 首轮实施历史

实际实施基线 `9816953253c86eed657f3817d774871c006ce6fd`。正常激活后为 in_progress，当前活动角色为 implementer，十条独占路径生效。源实现固定于 `031db58fe733e792b7035d469b7561226cdf54e9`。Schema 与结项检查共用普通等待状态的固定记录判定，写入恢复走现有预留。独立技术审查发现的历史校验问题已加入定向修复和回归。实施源和实际主线继续经过完整官方 CI 与独立审查，随后按正常 Review 和结项流程办理。[当前逐路径台账](changed-files.md#当前实施) · [实现与复验](wait-lifecycle-implementation/README.md) · [实际补登记 CI #1287](https://github.com/ElectricDogCN/Guize/actions/runs/46552141539)

## 结项校验补充历史

实际目标基线 `eb9949c1eaf7a6ab186c2bfc5e644fc426ed037a`。任务继续为 reserved，沿用同一 Issue、分支、角色、租约到期时间和 Foundation 集成顺序。补登记结项校验及其直接回归两个 MOD-GOV 路径，累计十条明确独占路径。以 `git rev-parse HEAD` 固定候选。

用 POC-007 的现有任务登记构造隔离等待快照，写入名额从三个减到两个。现有转换、历史、协作及范围检查接受这一状态。结项校验独立把该普通等待任务视为正在执行，要求已经释放的租约。结项与 Schema 将共同核对相同的等待证据和 Task 身份。Foundation 和执行中的普通任务继续要求有效登记。

本次只更新 Registry、Task Spec、交接和隔离诊断材料。两条新增范围的代码与测试保留实际基线字节。正式实现以前进的实际主线和准确登记为准，原 1,078 项、当前 1,110 项、官方 CI 以及每个作业 30 分钟上限继续纳入验收。[隔离诊断](finalization-activation-diagnostic.json) · [公开复现、输入和原件索引](finalization-activation-reproduction/README.md)

## Schema 校验补充历史

实际目标基线 `0a1427110ff7d8921d1021be6e3920d7c840a674`。任务继续为 reserved，使用同一 Issue、分支、角色、到期时间和 Foundation 集成顺序。新增两条精确 MOD-GOV 独占路径，累计八条。当前候选提交以 `git rev-parse HEAD` 固定。

在实际基线用合成普通任务复现总 Schema 校验拒绝无租约的 `blocked` 状态。该校验与批准的等待释放行为直接冲突。补充登记 `scripts/check-schemas.py` 和 `tests/governance/test_check_schemas.py`。历史 Task 与 Registry 绑定函数保持等价，普通无登记的等待状态须有固定检查点。[合成复现](schema-activation-diagnostic.json)

四条语义变更路径是当前 Registry、本 Task Spec、本交接和合成复现。两条新增范围的代码和测试字节均以实际基线为准。保留原 1,078 项、现行 1,110 项和每个作业 30 分钟上限。独立审查、完整官方源 CI 和实际主线验证完成后，从新的实际主线激活。

## 初始登记历史

任务 OPS-038 · [Issue #383](https://github.com/ElectricDogCN/Guize/issues/383) · 分支 `chore/OPS-038-wait-lease-release`。实际基线 `4700bf8eaaa6642123eb3e560534430a5a326452`。当前为 reserved，活动角色为 coordinator，实施和集成为 /root，独立审查为 /root/independent_review。租约 2026-11-30T22:31:30Z 至 2026-12-07T22:31:30Z，Foundation 序号 30，共享路径为空。

初始预留固定实际基线 4700bf8eaaa6642123eb3e560534430a5a326452。受测修订源为 e1d849a6f29934f348e1800966cf0dfb65a30fd8。初始登记包含六条 MOD-GOV 独占路径和任务自有证据。预留阶段录入任务、租约、权限和证据。

### 初始范围与契约

Task Spec v2、Program Plan v1、Active Work v1。消费 CONTRACT-TASK-SPEC、CONTRACT-PROGRAM-PLAN 和 CONTRACT-ACTIVE-WORK。相对实际主线净改 49 条路径，均为本任务三个生命周期条目、自有说明和受测原件。[逐路径台账](changed-files.md)

[精确命令与退出码](commands.txt) · [27 份原件清单](native-reservation-e1d849a6/SHA256SUMS) · [初稿两个真实拒绝](initial-reservation-35ced3a0/SHA256SUMS)。后续须通过完整官方源 CI 和同头独立审查后普通合入。实际预留完整复验和独立终验后，实施者从实际主线承接。

### 初始承接与撤回

实际预留完整 CI 和独立终验通过后，实施者从该实际主线激活本任务。先核对等待和恢复所用的六条现有控制与回归，再按范围实施和验证。独立审查员比较现有状态、恢复后的新登记及真实冲突拒绝结果。

候选未合入时撤回预留 PR，保留原生输出。已合入的错误声明通过新受审元数据变更前向纠正。取消任务时按正常生命周期释放自己的登记并保留原记录。
