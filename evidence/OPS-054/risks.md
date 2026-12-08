# OPS-054 风险与恢复

登记前主线或活动任务变化可能影响租约及高风险容量，审查应核对实际基线。登记合入前可关闭登记 PR，使主线保持原状。登记合入后按生命周期办理预留收口。实施合入后若需恢复该依赖，由新规划修订走登记和独立审查。

```bash
git diff --name-status origin/main...HEAD
git diff origin/main...HEAD -- specs/coordination/program-plan.yaml
```
