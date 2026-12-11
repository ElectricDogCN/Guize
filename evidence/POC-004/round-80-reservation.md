# POC-004 第 80 轮恢复登记与证据盘点

本 PR 从实际主线 `803a57b046a08a84fdcc3dbd1da49ae580a4372f` 恢复 Issue #444 的 `blocked → reserved/coordinator`。Program 的任务及 POC 条目、Active Work、Task Spec 使用同一状态和角色。依赖仍为已结项的 GZ-010，产出仍为 POC-04-EVIDENCE。恢复后有 3 个活动任务、1 个高风险任务。保持原独占路径、共享组和顺序。合入前可撤回候选。合入后如须释放租约，按等待流程在届时实际主线建立本任务检查点。

沿用 [#509 留存的检查点](wait-checkpoints/c2979d8f7dd45914017ba4e2d7eb0db38d169a2d.json)，并保留 [联合实测等待记录](wait-checkpoints/975352361c3d094437153f07d3642b342aac56a1.json)。按 Program 的依赖准入口径推进本地 W8 验证。本地档案使用 [固定计划](../../specs/poc/plans/POC-004.yaml) 的 local-v1。

## 已有实测与待核原件

| 请求 | 证据与下一步 |
| --- | --- |
| 配额、水位 | 固定源 `975352361c3d094437153f07d3642b342aac56a1` 的联合窗口测量容量上限、实际最低空闲、最大预留及高低水位。正式归档时回读采集原件。纳入临时本地数据集创建、挂载、卸载及删除的逐步回执。 |
| 写与并发读 | 固定联合窗口记录顺序吞吐和延迟，并记录两条 WebDAV 读取与迁移、备份恢复的共同区间。核对每次写入和每条读取的字节数、时钟边界与原始请求输出。单次写速及两条读流同窗的聚合速率如需补测，按单调时钟计总有效字节除以观察区间秒数，分别记录写到本地独立存储及认证 WebDAV 读取，注明同步写和缓存条件。 |
| SIGKILL 与磁盘满 | 第 76 轮 M1 日志已记录真实同步任务进入 RUNNING 后向 OpenList 发送 SIGKILL、源失败、服务恢复及重新读取。固定联合窗口的水位控制主动拒写。补采独立限容卷真实 ENOSPC、既有文件摘要、释放空间、重试与清理，保存错误原文和命令退出码。 |
| M1 AssetVersion | 第 76 轮使用 WSL、OpenList 和真实 PostgreSQL。故障期同步为 FAILED / SOURCE_UNAVAILABLE，库中 `counts|1|0|0`，同任务重试成功后出现一条 AssetVersion。复跑入口为 `bash edge/ats/m1-local-up.sh --fault-drill`。ENOSPC 对真实 M1 路径的影响需要独立观测。 |

固定联合窗口的六项输入 Git 对象与 OPS-050 的报告一致。该报告记录 17 项观测及 130 条原件引用，并记录固定投影已通过当时的正式校验入口。当前 POC-004 目录留有回执、检查点和摘要，本地盘点仍待定位受限归档、校对 130 条原件及复验正式公开槽。见 [OPS-050 固定源记录](../OPS-050/test-results/implementation-fixed-source.json)、[原件摘要](../OPS-049/clock-archive-admission-intent.json)、[M1 原始日志](../GZ-013/test-results/wsl-r76-fault-cache.txt) 和 [既有联合采集入口](../../poc/POC-04-truenas/local_v1/README.md)。

## 执行和验收

登记的准确 PR 头及合入后的实际主线接受后，从新实际主线另提交 `reserved → in_progress/implementer`。新增实验事前固定 WSL、OpenList 构建、执行代码、合成样本、独立 PostgreSQL 和限容卷，登记审查人签核后开跑。记录容量、文件及版本前后状态、PID 和请求状态、字节计数、原始日志与退出码。使用仅归本次实验所有的临时进程和挂载目录，回滚时结束子进程、卸载限容卷、清理样本目录并核对退出后的状态。保留失败及超时原文。

需要 TrueNAS/iSCSI/ZFS、生产 500 GiB 空间底线及约 700 TB 场景的真实覆盖继续按生产门槛验收。后续正式归档须复验固定原件、取得事后独立签核和通过完整官方 CI。正式结果索引当前为 `not_started`。

本候选验证入口为任务文件、证据完整性、Program 状态与历史、协调及官方 Governance Gate。实际 PR 回执绑定其准确 head。
