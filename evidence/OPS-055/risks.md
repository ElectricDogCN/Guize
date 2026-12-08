# OPS-055 风险与回滚

实际合入前须核对主线第一父、租约、容量和原声明。若登记撤回，可关闭登记 PR。若登记已合入，按生命周期办理预留收口。实施后如需回滚依赖调整，按独立规划修订处理。

```bash
git diff --name-status 614ce34373768b30a99b4ac5630765b46a60383f...HEAD
git diff 614ce34373768b30a99b4ac5630765b46a60383f...HEAD -- specs/coordination/program-plan.yaml
```
