# GZ-013 预约交接

[Issue #563](https://github.com/ElectricDogCN/Guize/issues/563)。预约分支 `chore/GZ-013-reservation`，登记基线 `8063aae76e6d1382aaf496b2c20f6d2207a03ed9`，实施分支 `chore/GZ-013-m1-webdav-playback`。提交 SHA、命令退出码与官方 CI 产物以预约 PR HEAD 对应的 Actions 回执为准。[改动清单](changed-files.md) · [验证命令](commands.txt)。

Coordinator 与 Implementer 为 `/root`，Reviewer 为 `/root/independent_review`，Integrator 为 `ElectricDogCN`。UTC 租约 `2026-12-10T10:25:06Z` 至 `2026-12-17T10:25:06Z`，共 168 小时。W12 集成顺序 1，策略 `merge`，无共享路径。Task Spec v2、Program 和 Registry v1，消费版本见 [Task Spec](../../specs/tasks/GZ-013.md)。

实际登记基线的五项直接前置均为 `completed`。GZ-012 提供工程骨架，POC-003 提供 ATS Range 与缓存键实测，POC-005 提供 OpenList 样本与发现成本证据，POC-007 提供本地播放路径与 Range 证据，GZ-036 提供已交付 WebDAV 插件。登记前活动任务为 POC-008（review）与 OPS-057（reserved），容量 2/3、高风险 0/1。登记候选为 3/3、高风险 1/1。

## 实施与失败路径

| 链路 | 成功判定 | 失败判定 |
| --- | --- | --- |
| 真实 OpenList/WebDAV | 接入 GZ-036，探测固定 OpenList 构建，完成有界目录发现、版本元数据和受限字节读取 | 来源不可达、鉴权失败及 ETag 漂移时按契约上报，且不提交部分结果 |
| AssetVersion | 归一来源对象、逻辑资产和内容版本，重复同步幂等，版本变化生成可追踪记录 | 重放不增加副本或版本，冲突或部分失败不留下不一致的资产、任务及事件 |
| ACL 播放授权 | 在读取前核验 ACL，发放与主体和版本绑定的受限授权 | 无权、过期或撤销时拒绝，跨主体请求不得取得缓存中的媒体内容 |
| ATS Range 播放 | 校验 206、Content-Range、实际返回字节与固定版本一致，验证播放器 seek 及缓存命中 | 越界 416 校验响应，源故障与版本不匹配不交付错误字节，撤销后重试和缓存路径同样执行授权 |

M1 开跑前依据 [GZ-009 验收摘要](../GZ-009/summary.md) 和 [界面操作映射](../../specs/ui/ui-contract-v1.yaml) 固定构建、样本长度与摘要、主体和版本、Range 集合及预期成功／失败。用 `probeDataSource`、`syncDataSource`、`listSourceObjects` 对照来源，用 `listAssetVersions` 核验版本，用 `getAssetAcl`、`replaceAssetAcl`、`createPlaybackPlan`、`revokePlaybackGrant` 对照授权与撤销。ATS 字节请求另外留存原始响应及摘要。

预约 CI 通过后交独立 Reviewer 核对元数据与租约，再由 Integrator 提请批准。登记实际合入后，Implementer 从当时的 main 创建登记分支并激活，先落实 [首批文件与本地验证](follow-ups.md)。[风险与回滚](risks.md)。
