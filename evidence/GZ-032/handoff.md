# GZ-032 独立登记交接

任务 GZ-032 · [Issue #378](https://github.com/ElectricDogCN/Guize/issues/378) · 分支 `chore/GZ-032-cli-bootstrap`。实际基线 `170c64092f7985f7c14c422aa728e8f1066b5c11`，固定受测源 `2c5c30aee65dd31cc8301e346d694e951a26d5bb`。本交接提交直接继承该源，发起审查时以 `git rev-parse HEAD` 固定候选。

Owner 为 ElectricDogCN。协调、实施、集成为 /root，独立审查为 /root/independent_review。本阶段角色是 coordinator，租约期 2026-11-30T19:02:47Z 至 2026-12-07T19:02:47Z。Task Spec v2、Program Plan v1 与 Active Work v1。模块只持自己的编译和测试路径。W5 集成顺序 1，共享写入为空，无模块前置。

## 实际文件

- `evidence/GZ-032/EVIDENCE-STRUCTURE.md`
- `evidence/GZ-032/assumptions.md`
- `evidence/GZ-032/changed-files.md`
- `evidence/GZ-032/commands.txt`
- `evidence/GZ-032/follow-ups.md`
- `evidence/GZ-032/handoff.md`
- `evidence/GZ-032/risks.md`
- `evidence/GZ-032/scope.md`
- `evidence/GZ-032/summary.md`
- `evidence/GZ-032/test-results/README.md`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/tasks/GZ-032.md`

## 验证与后续

专用容器的 13 项原生登记通过。[确切命令、退出码与原件摘要](commands.txt) · [原生结果和首稿失败](test-results/README.md)。目前只验证登记元数据，后续实施才验证真实 Linux 与 Windows 入口。

独立审查者核对固定候选、范围及完整官方源 CI，集成者完成普通合入并复验真实主线。实际登记独立签收后，实施者从该基线承接，只在 guizectl 与自身证据中开发、构建和验证。未合入时可撤回候选。已合入后的撤回走正常生命周期并保留登记证据。
