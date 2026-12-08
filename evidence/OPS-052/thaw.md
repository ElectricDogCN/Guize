# OPS-052 Program 解冻

## Owner 批准的一次性解冻例外

关联 [OPS-052 / #514](https://github.com/ElectricDogCN/Guize/issues/514)。本 PR 将 Program 从 `frozen` 切换为 `active`，原样保留 `recovery`，并新增解冻说明。

- 扫描器修复已进入实际主线 `4465743f039df9cf7ba086af3215973c06e5486c`。[官方 CI #1526](https://github.com/ElectricDogCN/Guize/actions/runs/47941025049) 和 [#1527](https://github.com/ElectricDogCN/Guize/actions/runs/47944529533) 均通过。冻结窗口内 1,145 项治理测试全部通过，`make verify` 退出码为 0。两份固定原件均通过限定场景扫描，7 项真实凭据样式和 5 项相似写法均按预期拦截。
- 第 20 轮（续 2）逐行确认了规则冲突。`validate_foundation_claims()` 要求 Active Foundation 的 `baseSha` 等于当前 PR 的审计基线。既有值指向 `4465743f`，而归档后的审计基线已是 `d58ae1ee`。`validate_thaw_proof()` 要求从已验证提交到解冻基线只增加本任务 Evidence。若为满足前一条规则而在解冻基线推进 `baseSha`，就会引入 Active Work 和 Task Spec 的控制元数据，违反后一条要求。现有基线中 #519 的这类改动也会触发后一条检查。
- Owner 批准本次仅接受上述冲突直接导致的生命周期门禁失败及其汇总失败。其余检查必须真实通过。合并后立即按普通 MOD-GOV 任务登记并修复规则，明确历史证据锚点和本次审计基线的关系，并用回归测试覆盖正常解冻与非法元数据改动。

归档证明位于 [evidence/OPS-052/freeze-recovery/proof.json](freeze-recovery/proof.json)。

## 候选验证与撤回

基线为 `d58ae1ee5d79a0ee62fc9c35053c2f34fb65e6ee`。用 `git diff --check origin/main...HEAD` 和 `git diff origin/main...HEAD` 核对补丁，再查候选 HEAD 的官方 Governance Gate 作业和失败步骤。合并前可关闭本 PR 撤回候选。合并后的状态回退须由 Owner 发起独立变更。
