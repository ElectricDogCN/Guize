# GZ-012 风险与回滚

合入前核对 PR 基线与实际 main，以及租约和 3/1 容量。关闭未合入的预约 PR 即可撤回候选。合入后若需撤回，按正常生命周期另提仅元数据的取消与释放 PR，保留审查和官方 CI 回执。

撤回前后用以下命令核对实际主线的 GZ-012 状态和 Registry 记录。

```bash
git fetch origin main
git diff 3805b0ed05b3278f9acd5466ae5c61c3b4b645d2 origin/main -- specs/coordination/program-plan.yaml specs/coordination/active-work.yaml specs/tasks/GZ-012.md
```
