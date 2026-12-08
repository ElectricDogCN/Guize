# GZ-012 预约交接

- Issue [#537](https://github.com/ElectricDogCN/Guize/issues/537)。预约分支 `chore/GZ-012-reservation`，预留基线 `3805b0ed05b3278f9acd5466ae5c61c3b4b645d2`，实施分支 `chore/GZ-012-engineering-scaffold`。登记提交 SHA、原始退出状态与作业结果以预约 PR 当前 HEAD 对应的官方 Actions 回执为准。
- Coordinator 与 Implementer 为 `/root`，Reviewer 为 `dsh-host-review`，Integrator 为 `ElectricDogCN`。使用 merge，W10 集成顺序 2，无共享路径。UTC 租约为 `2026-12-08T18:46:56Z` 至 `2026-12-15T18:46:56Z`，共 168 小时。
- GZ-005、GZ-006、GZ-007、GZ-008、GZ-009、GZ-031、GZ-032、GZ-034、GZ-037 九项直接依赖均为 `completed`。OPS-054 已结项，其规划修订移除了 GZ-012 对 POC-008 的直接依赖。GZ-020 的发布闭包仍含 POC-008。[OPS-054 修订](https://github.com/ElectricDogCN/Guize/pull/533) · [OPS-054 结项](https://github.com/ElectricDogCN/Guize/pull/536)
- Program active。预约前 POC-008（review）和 OPS-053（reserved）占 2/3，高风险 0/1。此预约合入后为 3/3、高风险 1/1。三项路径租约应由协调门禁核验。
- Task Spec 为 schemaVersion 2，Program 与 Active Work 均为版本 1。固定消费的机器契约版本见 [Task Spec](../../specs/tasks/GZ-012.md)，实际文件、范围、命令和限制见 [改动清单](changed-files.md)、[范围](scope.md)、[验证命令](commands.txt) 与 [风险及回滚](risks.md)。
- Reviewer 对同一 HEAD 校验登记、依赖、路径租约及完整官方 CI。Integrator 待独立审查通过后决定是否合入。登记实际进入 main 后，由 Implementer 在最新 main 创建预留实施分支并更新自身激活元数据，再提交骨架候选。
- 骨架实施范围含 Java 17 Spring Boot 3 模块化单体目录与构建、Python 服务及 Worker 打包、前端入口、Player 构建联验，以及 Go 构建与语言 CI。Go Worker 目录的实施输入是既有 Worker 协议和 MOD-WORKER 所有权。当前 Go 基线是 `guizectl/` CLI，Worker Agent 安装链由 Python 提供。详见 [实施承接](follow-ups.md)。

## 第一批候选

[实施交接、实际文件、验证、限制及回滚](first-batch.md)。
