# GZ-012 第一批实施交接

- 任务 GZ-012，WP-M0-06，关联 Issue [#537](https://github.com/ElectricDogCN/Guize/issues/537) 与预约 [PR #538](https://github.com/ElectricDogCN/Guize/pull/538)。基线 `2b76cbed04f00f0f6eb1121dc1253515d4a0601b`，分支 `chore/GZ-012-engineering-scaffold`。
- Coordinator 和 Implementer 为 `/root`，独立 Reviewer 为 `dsh-host-review`，Integrator 为 `ElectricDogCN`。高风险，W10 集成顺序 2，无共享路径，租约至 `2026-12-15T18:46:56Z`。
- 目标为五个 Java 领域模块的构建和 Spring 上下文冒烟、既有 WebDAV 的离线回归、可构建的 Player 样例、可运行的 Go Worker 和第一批语言 CI。
- 输入为 [已冻结 V1 需求](../../specs/requirements/product-requirements.md)、[模块所有权](../../specs/designs/module-ownership.yaml)、[Java 架构 ADR](../../adr/0002-modular-monolith-control-plane.md)、[WebDAV ADR](../../adr/0009-alist-openlist-webdav-only.md)、[Worker V1](../../contracts/workers/v1/README.md)、[Task Spec 及其固定契约](../../specs/tasks/GZ-012.md)。第一批只验证工程入口和既有输入，不引入业务 API、数据库表、迁移、权限策略或部署变更。
- 写入限定于已有声明。Go Worker 使用 `services/guize-worker-agent/`，Range 冒烟使用 `build/`，WebDAV 直接测试既有源文件。`edge/` 和 `tests/e2e/m1/` 需要先更新并审查范围登记。
- 第一批验收为本机可复现验证、同一 PR HEAD 的四项 Language CI 和完整 Governance Gate。范围、测试回执、剩余事项及回滚随候选交给独立 Reviewer。候选 PR 可直接关闭，合入后恢复须由 Integrator 走前向修复流程。

## 目录与验证

```text
backend/pom.xml
backend/guize-{identity-access,source-management,asset-catalog,task-workflow,audit}/
  pom.xml
  src/main/java/com/guize/<模块>/<模块>Module.java
  src/test/java/com/guize/<模块>/<模块>ModuleTest.java
player/
  package.json
  index.html
  build.mjs
  test/registration.test.mjs
services/guize-worker-agent/go-worker/
  go.mod
  main.go
  main_test.go
build/m1-range-smoke.py
.github/workflows/language-ci.yml
```

| 模块 | 能编译或构建 | 能跑 | 未完成 |
| --- | --- | --- | --- |
| Java Identity Access | Java 17 reactor | Spring 上下文测试 1 项 | IAM 业务与专项契约测试 |
| Java Source Management | Java 17 reactor | Spring 上下文测试 1 项 | 来源业务 |
| Java Asset Catalog | Java 17 reactor | Spring 上下文测试 1 项 | 资产目录业务 |
| Java Task Workflow | Java 17 reactor | Spring 上下文测试 1 项 | 任务派发和执行 |
| Java Audit | Java 17 reactor | Spring 上下文测试 1 项 | 审计存储和读取 |
| Java Bootstrap（既有） | 纳入 reactor | 既有测试 2 项 | 五个新模块接入真实业务启动链 |
| Python WebDAV（既有） | compileall | WSL 上既有离线测试 6 项 | Windows 原生的中文路径测试失败，按连接器任务跟进 |
| Python Worker（既有） | compileall | 1 项测试覆盖固定 SDK 的 40 条向量及篡改拒绝 | 完整安装制品与依赖锁定进入统一语言 CI |
| Player | npm ci、npm build | 1 项 Node 单测及 Chromium 构建产物冒烟 | 管理端入口和真实播放联调 |
| Go Worker | 独立 Go module 编译 | 1 项单测，运行可执行文件 | 接入固定 Worker 协议及 Go conformance |
| Go CLI（既有） | go test 编译 | 既有测试和子用例 | 本轮继续复用 |
| M1 Range 冒烟 | Python compileall | 原型返回 206、`bytes 0-15/16044` 和 16 字节，未知资产走拒绝退出路径 | 正式 `tests/e2e/m1/` 目录需先登记 |
| Edge | — | — | `edge/` 需先登记，由 MOD-EDGE 承接 |

激活提交 `81092bea1378088e79ec30ad8c9b26aa79443f2c`。功能及工作流提交 `61fe0a3d701e02aebae461a38eba0dd9cc716fb2`。最终候选及实际文件以 PR HEAD 和 [GitHub 文件差异](https://github.com/ElectricDogCN/Guize/compare/main...chore/GZ-012-engineering-scaffold) 为准。

[本机命令和退出码](test-results/first-batch-local.txt) · [Player Chromium 截图](screenshots/player-queued.png)。Java、Go 与 Python 主要验证使用本机 WSL，Windows 使用 Node、Chromium 及本机 M1 行为原型。Range 运行使用临时数据库与内置 WebDAV 样本。

GitHub Actions 在 Ubuntu 运行 Java、Python 3.11、Frontend、Go 四个构建与测试作业。既有 Governance Gate 独立执行。官方作业结果以同一 PR HEAD 的 Actions 结论为准。[语言 CI](https://github.com/ElectricDogCN/Guize/actions/workflows/language-ci.yml?query=branch%3Achore%2FGZ-012-engineering-scaffold)

## 交审与回滚

Reviewer 验证实际基线、三处激活元数据、登记范围、同一 HEAD 的语言 CI 和 Governance Gate，以及本机失败与延期事项。Integrator 在独立审查后按原生命周期及 merge 策略办理。本批停在候选审查，GZ-012 仍使用原租约和高风险名额。拒绝候选时关闭候选 PR 即可保留主线预约状态。合入后如须回滚，由 Integrator 按当时生命周期另提受审的前向修复并复跑相同门禁。

下一批按现有 Task 继续补核心模块组合、管理端入口、依赖锁、机器契约及模块边界检查，以及 Go Worker 固定 Schema/SDK conformance。Edge 样例与正式 M1 e2e 目录先完成登记范围审查。
