# GZ-032 登记摘要

登记独立 Go CLI 骨架及其写入范围。

## 产品实现

实际登记主线 [a8db2894](https://github.com/ElectricDogCN/Guize/commit/a8db2894ff8a6e7d1b5ea4a4dde8e10ec45468a7) 在 [官方 #1274](https://github.com/ElectricDogCN/Guize/actions/runs/46500183727) 通过全部五个作业、1,110 项及独立实际终验。由三项登记元数据激活 f419f168，独立实现 guizectl。产品源 bee2052bfd4108061e1aff2aabbd160d2fe686fc，guizectl Git 树 3d5e748cd420119c836960e51739290a8cb13d2a。

固定 Go 1.27.4，Linux 与 Windows 均执行原生单测和 10 次真实命令调用。无参数、帮助和版本成功时输出标准输出，错误用法写标准错误并退出 2。标准输出写入失败的单元测试也通过。产品代码只用标准库。命令、原始记录和制品摘要可取回。[运行回执](runtime-bee2052b/runtime-receipt.json) · [原件清单](runtime-bee2052b/SHA256SUMS)

## 正常 Review

实际实施 [PR #380](https://github.com/ElectricDogCN/Guize/pull/380) 普通合入 `7f168a38dfdf7a98e8445fe8e4ef3799d1b05ea1`。合入双亲和树对应固定预览，完整官方实际 #1276 首轮五作业通过。1,110 项逐一对应固定源 #1275，原 1,078 项全保留，最长作业 1,097 秒。实际 13 项原生检查与独立终验通过。guizectl 和原运行证据的 Git 子树逐对象一致，沿用 Linux 和 Windows 原运行结果。[实际官方 CI #1276](https://github.com/ElectricDogCN/Guize/actions/runs/46508980401)

[实际验收记录](implementation-main-7f168a38/acceptance.json) · [实际原生原件清单](implementation-main-7f168a38/native/SHA256SUMS)

## 正常结项

Status: PASS

此状态对应已受验的实际 Review 主线 5812ba78。结项候选继续经过自己的门禁。

正式 Review [PR #381](https://github.com/ElectricDogCN/Guize/pull/381) 在实际提交 `5812ba782a52c0967a62eb5102d71503db01fb99` 获得独立终验。完整官方 #1278 的五个作业和 1,110 个测试成功，原 1,078 项逐一保留。实际 13 项原生检查及登记状态通过独立验证。GitHub Issue #378 已关闭为 completed。结项继续引用原实施 #380 和实际实施 7f168a38。[实际 Review 官方 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46516979054)

[实际 Review 原件索引](accepted-review-main-5812ba78/acceptance.json)
