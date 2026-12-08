# GZ-012 实施承接

登记合入实际 main 后，先锁定语言构建入口。第一批候选包括 `backend/pom.xml`（聚合现有 `guize-bootstrap` 与首个模块）、`frontend/package.json`、`frontend/package-lock.json`、最小前端入口及其测试、`build/` 下的契约验证入口，以及 `.github/workflows/language-ci.yml`。Python、Player 与 Go 分别复用 `services/guize-worker-agent/pyproject.toml`、`player/package.json` 和 `guizectl/go.mod` 及现有测试。若加入 Go Worker 骨架，第一步在 MOD-WORKER 的 `services/guize-worker-agent/` 范围内确认独立构建目录、协议入口和最小 conformance 测试。

构建工具沿用仓库定义的 Java 17、Maven、Python 3.11 或兼容版本、Node/npm 及 `guizectl/go.mod` 固定的 Go 版本。实现 PR 记录具体版本、锁文件与各语言测试命令。
