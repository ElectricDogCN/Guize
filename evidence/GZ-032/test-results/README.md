# GZ-032 原生登记结果

固定源 `2c5c30aee65dd31cc8301e346d694e951a26d5bb`，实际父 `170c64092f7985f7c14c422aa728e8f1066b5c11`。专用只读容器的 13 项原生检查全部退出 0。27 份原件逐项复算，清单 SHA-256 `4dd29cb3191af63346316c802cca9d064e7df6c814bb2d2c74a05e4a08ed9a61`。[命令明细](../commands.txt)

首稿的 Program 字段和 Task 章节格式经原生检查指出并修正，保持 Issue、计划范围、模块依赖与租约。原登记头 `26d57f28ddd75a591610ac0611b0f2997cf1e610` 直接继承固定受测源，本次交接沿用这段历史。正式候选继续执行完整 GitHub 源与实际主线 CI 和独立验收。

## 取回和复验原件

[原始控制日志和退出码的 SHA-256 清单](../native-reservation-2c5c30ae/SHA256SUMS)。同一目录保存完整 27 份原件和清单。原件以 Git 常规文件保存，目录内属性防止换行转换。从 `evidence/GZ-032/native-reservation-2c5c30ae/` 运行 `sha256sum -c SHA256SUMS` 复验。日志中的容器路径使用当次通用检出目录。原件随本 PR 的证据提交可取回，正式 GitHub CI 继续针对当前完整源运行。
