# OPS-038 等待状态诊断复现

本目录保存 POC-007 等待状态的合成输入和检查原件索引。实际任务、分支、实验样本和媒体结果没有参与这次变更。

## 从公开基线复现两个拒绝

使用含有 `eb9949c1eaf7a6ab186c2bfc5e644fc426ed037a` 的 Guize Git 检出和仓库的 Python 治理依赖。在本补登记分支根目录运行以下命令。参数 `.` 指向使用原校验器的检出。脚本会核对两个校验器的 Git 字节，并在临时目录生成 Task Spec 副本。

```sh
python evidence/OPS-038/finalization-activation-reproduction/reproduce.py.txt .
```

脚本从固定公开提交读取 Program、Registry 和三个任务的 Task Spec，将 POC-007 的 Program、POC 镜像和 Task Spec 状态改为 `blocked`，并移除其对应 Registry 行。其他两条登记继续存在。命令退出 0 表示已复现两个预期拒绝。预期输出保存在 [公开基线复现](public-baseline-reproduction.txt)。[固定公开基线](https://github.com/ElectricDogCN/Guize/commit/eb9949c1eaf7a6ab186c2bfc5e644fc426ed037a)

## 原隔离演练资料

原演练基于局部实现，运行了 16 个正常控制。原合成提交和基线的身份记在 [结果索引](result-index.json)，它们是原执行标识。四个 [合成输入](fixture/) 保存原 Git 字节。索引记录文件对应的仓库路径、原命令参数、退出码、原输出 SHA-256 和可直接读取的归档输出。公开基线复现专用于核对两处旧校验器的拒绝。

归档把 CRLF 统一为 LF，将 Task Spec 输出中的本机工作树前缀替换为 `$(WORKTREE)`，并把命令索引中的本机解释器路径换成 `python`。原始摘要保留用于核对，归档摘要对应仓库里的公开文件。[公开文件摘要](SHA256SUMS)
