# GZ-036

输入为受验主线 `570cef89f9bd10b420591e398ff26d603e4fc1ee`的计划与 POC-005 本地验收。本次提交只处理登记。

## 固定审查与交接

Task `GZ-036`，Issue [#419](https://github.com/ElectricDogCN/Guize/issues/419)，分支 `feat/GZ-036-local-webdav`，实际基线 `570cef89f9bd10b420591e398ff26d603e4fc1ee`。已验登记提交 `9fafbd52faa363b9e6e739c17137c60e80ed6450`，树 `d1f32f5f4584fb40a440fd282a3a92bb90b5b1b2`，预览 `0fdd65b5a351e2ce362eaeaa19cca2c69bd18ce0`。绑定 [主线规划复验](https://github.com/ElectricDogCN/Guize/actions/runs/47078147239)。消费 `POC-05-EVIDENCE`，固定结果索引 Git 对象 `64d43dd89ef9ed736d80a7a44febd87ed285d7cd`。独占 WebDAV 产品路径和任务证据，W2 顺序 1，共享写入范围为空。

- Owner `ElectricDogCN`，Coordinator `/root`，Implementer `/root`，Reviewer `/root/gz022_planning_independent_review`，Integrator `/root`。登记阶段为 `coordinator`。登记提交的 13 条实际路径、原生命令、退出码及原文记录分别见 [固定输出](test-results/reservation-native-9fafbd52.json) 和 [复现命令](commands.txt)。13 项原生与普通合并预览冒烟均成功。旧头收到一项交接材料缺陷，当前修订补齐原件与交接；以新头官方结果和审查结论为准。
- 回滚时，未合入的登记可关闭 PR 并保留提交与证据供重建。已合入的登记按现有生命周期提交单独元数据调整，经原生及官方检查后释放本任务租约，保留 POC-005 和已经登记的同伴。
- Reviewer 在新固定头复核范围、可重建记录和完整源 CI，处理同头审查线程。Integrator 只合并已验的精确头，再按实际主线核对注册和原始官方分片。Coordinator 固定实际主线回执，Implementer 以该实际基线提交本任务的常规启用，再交付插件路径与任务证据。资产、权限和 ATS 仍由 GZ-013 联验。
