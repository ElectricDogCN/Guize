# OPS-056 风险与回滚

合入前核对实际主线第一父、容量、租约与原始声明。撤回待审登记时关闭登记 PR。合入后依照预留任务生命周期办理收口。

```bash
git diff --name-status 682c0e1e2db8f818fe37a904ea9f337d54ee1b8f...HEAD
git diff 682c0e1e2db8f818fe37a904ea9f337d54ee1b8f...HEAD -- specs/coordination/program-plan.yaml
```
