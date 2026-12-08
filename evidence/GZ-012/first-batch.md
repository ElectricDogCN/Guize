# GZ-012 第一批实施交接

- 任务 GZ-012，WP-M0-06，关联 Issue [#537](https://github.com/ElectricDogCN/Guize/issues/537) 与预约 [PR #538](https://github.com/ElectricDogCN/Guize/pull/538)。基线 `2b76cbed04f00f0f6eb1121dc1253515d4a0601b`，分支 `chore/GZ-012-engineering-scaffold`。
- Coordinator 和 Implementer 为 `/root`，独立 Reviewer 为 `dsh-host-review`，Integrator 为 `ElectricDogCN`。高风险，W10 集成顺序 2，无共享路径，租约至 `2026-12-15T18:46:56Z`。
- 目标为五个 Java 领域模块的构建和 Spring 上下文冒烟、既有 WebDAV 的离线回归、可构建的 Player 样例、可运行的 Go Worker 和第一批语言 CI。
- 输入为 [已冻结 V1 需求](../../specs/requirements/product-requirements.md)、[模块所有权](../../specs/designs/module-ownership.yaml)、[Java 架构 ADR](../../adr/0002-modular-monolith-control-plane.md)、[WebDAV ADR](../../adr/0009-alist-openlist-webdav-only.md)、[Worker V1](../../contracts/workers/v1/README.md)、[Task Spec 及其固定契约](../../specs/tasks/GZ-012.md)。第一批只验证工程入口和既有输入，不引入业务 API、数据库表、迁移、权限策略或部署变更。
- 写入限定于已有声明。Go Worker 使用 `services/guize-worker-agent/`，Range 冒烟使用 `build/`，WebDAV 直接测试既有源文件。`edge/` 和 `tests/e2e/m1/` 需要先更新并审查范围登记。
- 第一批验收为本机可复现验证、同一 PR HEAD 的四项 Language CI 和完整 Governance Gate。范围、测试回执、剩余事项及回滚随候选交给独立 Reviewer。候选 PR 可直接关闭，合入后恢复须由 Integrator 走前向修复流程。
