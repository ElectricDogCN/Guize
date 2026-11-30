# GZ-032 独立登记交接

任务 GZ-032 · [Issue #378](https://github.com/ElectricDogCN/Guize/issues/378) · 分支 `chore/GZ-032-cli-bootstrap`。实际基线 `170c64092f7985f7c14c422aa728e8f1066b5c11`，固定受测源 `2c5c30aee65dd31cc8301e346d694e951a26d5bb`。本交接经原登记头 `26d57f28ddd75a591610ac0611b0f2997cf1e610` 继承该受测源，发起审查时以 `git rev-parse HEAD` 固定候选。

Owner 为 ElectricDogCN。协调、实施、集成为 /root，独立审查为 /root/independent_review。本阶段角色是 coordinator，租约期 2026-11-30T19:02:47Z 至 2026-12-07T19:02:47Z。Task Spec v2、Program Plan v1 与 Active Work v1。模块只持自己的编译和测试路径。W5 集成顺序 1，共享写入为空，无模块前置。

## 实际文件

净改 42 条路径，包括登记元数据、本任务证据和固定受测源的 27 份原件。[逐路径清单](changed-files.md) · [原始日志与退出码清单](native-reservation-2c5c30ae/SHA256SUMS)。

## 验证与后续

专用容器的 13 项原生登记通过。[确切命令、退出码与原件摘要](commands.txt) · [原生结果和首稿失败](test-results/README.md)。登记阶段的核验覆盖登记元数据。

独立审查者核对固定候选、范围及完整官方源 CI，集成者完成普通合入并复验真实主线。实际登记独立签收后，实施者从该基线承接，只在 guizectl 与自身证据中开发、构建和验证。未合入时可撤回候选。已合入后的撤回走正常生命周期并保留登记证据。

## 实施交接

实际 #1274 独立终验后，以 a8db2894 激活 implementer，实施源 bee2052b 保留正式登记有序历史。四个 guizectl 文件通过 Go 1.27.4 格式检查、静态检查、单测、Linux 与 Windows 构建，以及两端真实运行。文件、版本、测试命令和结果摘要随 [产品证据](runtime-bee2052b/SHA256SUMS) 可取回。

当前分支继续承担 GZ-032，Issue #378 保持 open。独立审查和完整官方源 CI 针对当前固定 PR 头执行。实际主线同时核对 guizectl 子树、对应实测和官方 CI，之后按正常 Review 和 Completion 释放任务。部署与回滚入口由对应实施任务交付。
