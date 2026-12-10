# GZ-013 风险与回滚

资产版本、ACL 撤销与 ATS 缓存键是联合验收重点。预约合入前可关闭其 PR，然后检查主线 Program 与登记。合入后的撤回走独立生命周期变更，由 Integrator 验证 Program 与 Active Work 一致后集成。实施联验使用隔离的测试来源，在开跑前记录样本、数据处置和恢复步骤。

```bash
git fetch origin main
git show origin/main:specs/coordination/program-plan.yaml
git show origin/main:specs/coordination/active-work.yaml
```
