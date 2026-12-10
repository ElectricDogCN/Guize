# POC-007 local-v1 联合采集

本次沿用 Issue #315 的登记和已批准的 POC-007 计划。受测 HEAD 为 `9d7c9e6d81118d79308486ea4e870667e8f57d62`。播放模块树为 `c9124fc342b30833f696e612d5709ea840d22166`，ATS Range 模块树为 `c65e93217b4fd0633491569554f9b06f964c67b7`。事前签核将源码、OpenList v4.2.6 linux/amd64、三个回环端口、两份合成样本及证书绑定到 2026-12-10 08:10–12:00 UTC。联合命令于 08:10:02.852975 UTC 启动，含运行时回收于 08:10:11.785959 UTC 退出 0。[事前签核](preflight-signoff.json) · [启动回执](launch-execution.json)

| 验证项 | 现场结果 |
| --- | --- |
| TLS 与 HTTP 头 | 严格验证 `localhost` 证书和主机名，协商 TLS 1.3 与 `TLS_AES_256_GCM_SHA384`。原件保留 Content-Length、ETag、Accept-Ranges 和适用的 Content-Range。 |
| 单段与多段 Range | 单段返回 206，`bytes 1024-131107/67108864`，130,084 字节。多段返回空正文 400，网关判定 `invalid_range`，未读取来源。 |
| If-Range | 命中返回 206，命中已预热缓存且零回源。落空返回 200 和完整 67,108,864 字节。 |
| 全量完整性 | 常规全量响应和 If-Range 落空响应的正文均匹配已批准的 64 MiB 样本 SHA-256 `9a30d2bb1a4f1eabcb41baa5b6518628411ba8ac668fc1e7085983261aa5f419`。 |
| 分段读取与 RSS | 常规全量来源读取保留 64 段，单次读取峰值 65,536 字节。GNU time 记录采集命令的最大 RSS 为 94,088 KiB，OpenList 进程 VmHWM 为 73,176 KiB。 |
| 授权与缓存 | 匿名、过期、跨用户身份均返回空正文 403，未命中缓存且零回源。直连来源返回空正文 401，管理与 Worker 拒绝均为 403，授权 Worker 读取 42 字节。 |
| 限流 | 0.744 秒内依次返回 206、206、206、206、429，符合固定 1.25 秒窗口；五次均零回源。 |
| 回收 | OpenList 进程、三个监听端口、运行目录和中转文件均已回收。原件逐一按字节数和 SHA-256 复算后归档。 |

[执行记录](execution.json) · [播放回执](capture/playback/replay-result.json) · [多段 Range](supplemental/multipart-range.json) · [If-Range 落空](supplemental/if-range-miss.json) · [运行时回收](runtime-cleanup.json) · [中转回收](staging-cleanup.json)

实际命令及输入配置见 [事前提案](preflight-proposal.json)。采集由隔离 Linux 网络和挂载命名空间承载。执行记录绑定原始输出清单，归档清单再绑定收到的原件。[归档清单](archive-transfer.json) · [事后签核](result-signoff.json)

本 PR 提交隔离回环结果。公网 IPv6、DDNS、高端口、Tunnel/CDN 和公网大文件验收仍按原计划执行。合并前可关闭结果 PR。正式结项按任务生命周期办理。

首次离线校验指出配置的测量 ID 顺序需要按机器契约排序。审查人保留事前签核以及当时签核的配置原件，并记录了仅排序的归档投影和失败原文。排序后的记录复验通过。[原配置](profile-configuration.original.json) · [独立归档校正回执](profile-configuration-normalization.json)
