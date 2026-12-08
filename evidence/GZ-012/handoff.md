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

## 结项候选与 GZ-013 接续

Status: PASS — 实施与独立审查已进入主线。

- GZ-012、[Issue #537](https://github.com/ElectricDogCN/Guize/issues/537)，WP-M0-06。预约 [PR #538](https://github.com/ElectricDogCN/Guize/pull/538) 合入 `2b76cbed04f00f0f6eb1121dc1253515d4a0601b`，实施 [PR #539](https://github.com/ElectricDogCN/Guize/pull/539) 合入 `d91e84bd5783944bb48e2b26219e6630045108ae`，[独立审查 #541](https://github.com/ElectricDogCN/Guize/pull/541) 合入 `9567278961fe588d57d09bfa1b3131bd14694c0f`。本候选以该主线建立 `chore/GZ-012-completion`，其准确 HEAD 由结项 PR 和 Actions 记录。
- Coordinator 与 Implementer 为 `/root`，Reviewer 为 `dsh-host-review`，Integrator 为 `ElectricDogCN`。沿用 merge、W10 顺序 2、无共享写路径及 [Task Spec](../../specs/tasks/GZ-012.md) 的固定契约。候选范围为 Task、Program、Active Work、Ledger 和四份自有结项证据。
- Java 17 reactor 已聚合既有启动器与 IAM、Source、Asset、Task、Audit 五个骨架模块，五模块各有 Spring 上下文测试。现有 Python Worker 和 WebDAV 离线用例、独立 Player Web Component、Go CLI 及 Go Worker 起步模块可复用。Player 有构建及 Chromium 冒烟，Go Worker 尚待接入固定 Worker 协议及 conformance。实际文件、依赖锁与后续工作见[实施交接](first-batch.md)。
- GZ-013 由 Coordinator 在依赖满足后另行登记。以 GZ-036 的 OpenList/WebDAV 探测、有界目录发现、元数据和限量读取为入口，接通 SourceObject 到 Asset/AssetVersion、ACL 与播放授权，再接真实 ATS Range 和现有 Player。使用获批样本覆盖正常 206、权限拒绝、撤权、错误版本及审计。仓内 `build/m1-range-smoke.py` 是合成范围冒烟，正式联验由 GZ-013 的 `edge/` 和 `tests/e2e/m1/` 范围承接。
- [验证命令](commands.txt)及[测试回执](test-results/README.md)绑定已合入实施与结项候选。Windows 原生 WebDAV 中文路径用例仍失败，WSL 离线六项通过。集成人核对候选 HEAD 的完整 Governance Gate 后交负责人决策。候选撤回时关闭 PR，并将 #537 恢复为打开以对齐仍处于 review 的主线。合入后的治理恢复走独立前向修复。
