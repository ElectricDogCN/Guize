# GZ-032 原生登记结果

固定源 `2c5c30aee65dd31cc8301e346d694e951a26d5bb`，实际父 `170c64092f7985f7c14c422aa728e8f1066b5c11`。专用只读容器的 13 项原生检查全部退出 0。27 份原件逐项复算，清单 SHA-256 `4dd29cb3191af63346316c802cca9d064e7df6c814bb2d2c74a05e4a08ed9a61`。[命令明细](../commands.txt)

首稿的 Program 字段和 Task 章节格式经原生检查指出并修正，保持 Issue、计划范围、模块依赖与租约。原登记头 `26d57f28ddd75a591610ac0611b0f2997cf1e610` 直接继承固定受测源，本次交接沿用这段历史。正式候选继续执行完整 GitHub 源与实际主线 CI 和独立验收。

## 取回和复验原件

[原始控制日志和退出码的 SHA-256 清单](../native-reservation-2c5c30ae/SHA256SUMS)。同一目录保存完整 27 份原件和清单。原件以 Git 常规文件保存，目录内属性防止换行转换。从 `evidence/GZ-032/native-reservation-2c5c30ae/` 运行 `sha256sum -c SHA256SUMS` 复验。日志中的容器路径使用当次通用检出目录。原件随本 PR 的证据提交可取回，正式 GitHub CI 继续针对当前完整源运行。

## 产品 Linux 和 Windows 的实际结果

[固定源码与运行身份](../runtime-bee2052b/runtime-receipt.json) · [全部文字原件清单](../runtime-bee2052b/SHA256SUMS) · [编译制品摘要](../runtime-bee2052b/ARTIFACTS.sha256)。

首轮容器以非 root 运行时无法写入挂载的缓存目录，停止在实际 vet 和单测前。修订隔离目录的所有者为该固定镜像用户，重建同一程序源。独立静态审查同步修订 README 中标准输出失败的退出说明，Go 源、单测和模块声明的字节保持一致。[原失败](../runtime-bee2052b/environment-rejected-4ab303b8.log)

- Linux 通过 gofmt、go vet、原生单测和 10 次进程调用。[构建原件](../runtime-bee2052b/linux-build.log) · [单测原件](../runtime-bee2052b/linux-unit.txt) · [进程原件](../runtime-bee2052b/linux-runtime.json)
- Windows 在实际系统运行已按摘要验证的 CLI 和编译测试程序，单测退出 0，10 次进程调用通过。[单测原件](../runtime-bee2052b/windows-unit.txt) · [进程原件](../runtime-bee2052b/windows-runtime.json)

从 evidence/GZ-032/runtime-bee2052b 运行 sha256sum -c SHA256SUMS 复算归档文字原件。按 [精确命令](../commands.txt) 构建可复现制品，再用 ARTIFACTS.sha256 核对三份二进制。归档保存二进制摘要。

## 实际实施主线终验

实际 #1276 的五个官方作业、1,110 个逐 ID 测试和 13 项原生控制已通过独立终验。原 1,078 条 ID 均保留。从 implementation-main-7f168a38/native 运行 sha256sum -c SHA256SUMS 复验 27 个原件。独立原记录和原生清单双向绑定实际提交。[实际终验索引](../implementation-main-7f168a38/acceptance.json) · [独立终验原件](../implementation-main-7f168a38/independent-review.original.json)

## 正常结项

Status: PASS

此状态对应已受验的实际 Review 主线 5812ba78。结项候选继续经过自己的门禁。

正式 Review [PR #381](https://github.com/ElectricDogCN/Guize/pull/381) 在实际提交 `5812ba782a52c0967a62eb5102d71503db01fb99` 获得独立终验。完整官方 #1278 的五个作业和 1,110 个测试成功，原 1,078 项逐一保留。实际 13 项原生检查及登记状态通过独立验证。GitHub Issue #378 已关闭为 completed。结项继续引用原实施 #380 和实际实施 7f168a38dfdf7a98e8445fe8e4ef3799d1b05ea1。[实际 Review 官方 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46516979054)

[实际原生结果清单](../accepted-review-main-5812ba78/native/SHA256SUMS) · [实际 Issue 回读](../accepted-review-main-5812ba78/issue-closed.json)
