# OPS-054 交接

- Issue [#531](https://github.com/ElectricDogCN/Guize/issues/531)，登记分支 `chore/OPS-054-gz012-dependency`，基线 `4034319ccaaf256392885f80b52b6c261be58e1b`。登记源提交和验证结果以该议题关联的登记 PR 与同一 HEAD 的 Governance Gate 回执为准。
- Coordinator 与 Implementer 为 /root，Reviewer 为 dsh-host-review，Integrator 为 ElectricDogCN。使用 merge，Foundation 集成顺序 45，无共享路径。租约从 `2026-12-08T16:42:57Z` 至 `2026-12-15T16:42:57Z`。
- 实际文件见 [改动清单](changed-files.md)。规划声明为 schemaVersion 1，Task Spec 为 schemaVersion 2。命令和核验入口见 [commands.txt](commands.txt)，限制与恢复路径见 [风险](risks.md)。
- 登记阶段依赖图保持原样。Reviewer 核对原始声明、专属元数据和官方 CI 后交由 Integrator 决定是否合入。
- 登记实际合入后，Implementer 以最新实际 `main` 为实施基线，在已登记的分支上另提实施 PR。依据门禁更新 OPS-054 自身激活元数据。仅在 `specs/coordination/program-plan.yaml` 的 `tasks` 中从 GZ-012 的 `dependsOn` 删除 `POC-008`。GZ-020 的发布闭包仍直接包含 POC-008。前端骨架沿用当前前端基线，后续选型由实施证据支持。[#298 结论](https://github.com/ElectricDogCN/Guize/issues/298#issuecomment-7511284733) · [资格复验证据](https://github.com/ElectricDogCN/Guize/tree/4034319ccaaf256392885f80b52b6c261be58e1b/evidence/POC-008/qualification-2026-12-08)
