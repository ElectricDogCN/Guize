# OPS-038 等待期间释放与恢复租约

受测实现 `031db58fe733e792b7035d469b7561226cdf54e9` 从已验收的实际主线 `9816953253c86eed657f3817d774871c006ce6fd` 启动。实施改动覆盖登记的五个校验器及其五个测试文件。[实际补登记终验 CI #1287](https://github.com/ElectricDogCN/Guize/actions/runs/46552141539)

普通任务等待外部条件时，Program 和 Task 保留 `blocked` 状态。等待变更移除自己的 Registry 行，并在任务自有证据下的 `wait-checkpoints` 目录追加以目标基线 SHA 命名的 JSON 记录。记录包含任务 ID、目标基线、此前状态、等待原因和恢复条件。转换检查核对真实目标、此前租约、Task 身份和自有变更。历史检查按路径检查实际引入的等待记录变更，能捕获中间提交修改后恢复的情形。已经进入实际主线的等待记录可通过验证过的干净同步合入其他工作分支。Schema 和结项检查共用等待记录判定。

恢复变更从当前目标主线重新预留，以新租约恢复写入权。原规则继续核对依赖、路径、集成顺序和容量。仍持租约的旧 `blocked` 记录沿原规则处理。Foundation、全局冻结和本次无关的已完成记录沿用各自规则。

## 重放定向回归

在包含受测实现的完整 Guize Git 检出运行以下命令。测试建立临时 Git 仓库或读取既有的治理测试样本。发布前和实际主线各自运行完整官方 CI。

```sh
python -m pytest -q tests/governance/test_program_plan_transitions.py tests/governance/test_program_plan_history.py tests/governance/test_program_lifecycle_guards.py tests/governance/test_check_schemas.py tests/governance/test_program_plan_finalization.py -k 'wait_release or wait_resume or wait_checkpoints or wait_checkpoint_history or wait_snapshot or blocked_program_task or ordinary_blocked_tasks'
```

此前用 POC-007 登记构造的隔离快照包含四份合成输入。原校验器的两个拒绝、复现命令和旧结果已经归档。完整实现对该合成状态的回归用于核对所有正常控制使用同样的等待语义。[固定合成输入和旧结果](../finalization-activation-reproduction/README.md)

初版完整实现的 16 项隔离控制全部通过。历史修订后，受影响的历史和生命周期控制分别复验通过。最终受测源的专用 Linux 13 项原生检查和 10 项定向回归均通过。原 1,110 个测试 ID 逐项保留，共收集 1,120 项。[隔离回归索引](isolated-wait-receipt.json) · [专用环境结果](run-summary.json) · [收集对照](test-collection.json) · [文件摘要](SHA256SUMS)
