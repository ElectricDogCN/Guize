# GZ-013 预约证据索引

| Canonical entry | Compatible target | Reason |
| --- | --- | --- |
| test-results/ | commands.txt | 预约 PR 当前 HEAD 的 Governance Gate 保留原始测试产物。 |
| screenshots/ | N/A | 预约阶段无界面变化。 |
| api-samples/ | N/A | 预约阶段无 API 行为变化。 |
| migration-report/ | N/A | 预约阶段无数据迁移。 |
| performance/ | N/A | 预约阶段无运行时变化。 |
| security/ | commands.txt | 官方 Governance Controls 包含 Secrets 扫描。 |
| rollback-verification/ | risks.md | 记录预约撤回及核验命令。 |

## 第 72 轮本地实施

| 证据 | 位置 |
| --- | --- |
| 原始构建、单测和联验 | [test-results/](test-results/) |
| API 样例与权限检查 | [WSL E2E 输出](test-results/wsl-e2e.txt) 及 [固定验收](m1-acceptance.md) |
| 回滚验证 | [WSL E2E 输出](test-results/wsl-e2e.txt) 的 Spring Boot graceful shutdown 和 [交接](handoff.md) |
| 正式依赖与剩余验收 | [第 72 轮范围](round-72-scope/summary.md) |
