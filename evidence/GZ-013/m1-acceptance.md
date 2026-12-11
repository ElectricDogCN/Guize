# GZ-013 M1 本地验收

本轮使用回环 HTTP WebDAV 上的单一确定性 MP4 测试对象。样本为 1,664 字节，SHA-256 为 `8ee4194c28b66157ede3b8d434b5c37b9205368e4989bef20b37dc23627eaf5a`。Range 窗口为 `bytes=16-63`。原样本、响应字节及摘要由 [端到端脚本](../../tests/e2e/m1/test_webdav_playback.py) 固定。主体使用本地运行临时生成的独立会话凭据，媒体授权使用服务签发的短时凭据。服务与插件均起真实 HTTP 链路，WebDAV 来源由测试进程模拟。

| 场景 | 通过判定 |
| --- | --- |
| 来源登记 | 201，凭据只以引用绑定，返回体无凭据 |
| 首次同步与重放 | 两次 202 指向同一任务。首次状态返回哨兵，任务成功后能从来源对象查到唯一版本，新的同步键不会复制同一内容版本 |
| ACL 签发 | 非所有者 403。所有者得到 201、小于五分钟有效期、版本绑定和安全媒体路径 |
| 范围读取 | 精确 206、Content-Range、原样字节。越界 416 |
| 拒绝与撤权 | 跨主体使用、授权过期和撤销后重放均为 403。被拒绝请求不会增加 WebDAV GET 次数 |

对应验收 V1-0001、V1-0002、V1-0003、V1-0010 的本地切片。接口操作使用 [GZ-009 映射](../../specs/ui/ui-contract-v1.yaml)。正式 M1 仍需固定 OpenList、PostgreSQL、ATS 与播放器构建后完成实际部署链路验收。

## 第 73 轮经 ATS 的本地验收

在 WSL Ubuntu amd64 上启动 OpenList **v4.2.6**（发布提交 `2bdf16d`）、Apache Traffic Server **9.2.3** 和 #570 合入的 Java M1 应用。OpenList 的 Local 驱动通过 WebDAV 提供同一个 1,664 字节 MP4。用临时只读 WebDAV 账号访问来源。来源登记、同步和签发走应用控制 API，媒体读取走 ATS 的 `/media/v1/` 反向代理。

| 场景 | HTTP 与内容 | OpenList GET 增量 |
| --- | --- | --- |
| 登记、同步、签发 | 201 → 202 → SUCCEEDED → 201，唯一 AssetVersion 与来源对象及长度一致 | 同步阶段 1 次样本探测 |
| 授权 Range、匹配 If-Range、过期前读取 | 均 206，`Content-Range: bytes 16-63/1664`，48 字节与样本切片完全一致，SHA-256 `ae340b55f25b5b7471ed064200c9cc9614058120e599f9193492ab2c6edf589d` | 每次 1 |
| 越界 Range | 416，`Content-Range: bytes */1664` | 0 |
| 失配 If-Range | 412 | 0 |
| 跨主体、匿名、撤权后重放、过期后重放 | 分别 403 | 每次 0 |

ATS 逐请求日志中的入站及转发 Range/If-Range 一致，九次媒体事务均由应用生成响应且为 `TCP_MISS`。应用响应均带 `Cache-Control: no-store`。OpenList 原生 WebDAV 访问日志包含同步时的 PROPFIND、HEAD 和样本探测 GET，以及三次播放 GET。按 trace 对照 [真实联验原始输出](test-results/wsl-ats-e2e.txt)，其中包含 ATS 版本、实际应用配置、逐请求日志和测试退出码。[本地复跑入口](../../edge/ats/README.md)。

正式 exitGate 后续需完成 PostgreSQL 持久化与正式 IAM/OpenBao 的部署联验，覆盖浏览器播放器在实际链路上的 seek、授权失效及适用的缓存隔离和真实来源故障。还需核验 AssetVersion/ACL、受限输入引用及 Task 到六帧流程的交接，再走独立 Review、合入与完成登记。

## 第 74 轮 PostgreSQL + OpenList + ATS 联验

WSL Ubuntu 上使用隔离 PostgreSQL 16.16、既定 OpenList v4.2.6 和 ATS 9.2.3。实测源码为 `fa4e76d6becdc1853770e4269f8dc5a5bbf6d754`。Flyway 为测试库和联验库分别应用 V13，应用重启时校验历史并复用同一数据库。

| 场景 | 实测 |
| --- | --- |
| PG 集成 | 两项通过，覆盖跨连接并发登记、重复观察与签发、请求冲突、跨主体拒绝、过期边界、重复撤权及重开后的授权状态 |
| 联验中的登记与同步重放 | 应用重启前重放同步任务，使用新键再次同步相同对象。重启后以原登记键获得同一来源，只列出一个来源对象和一个资产版本 |
| 联验中的 Range 和授权 | 同一签发键重复返回同一计划。三次 206 各返回固定 48 字节，每次增加一次 OpenList GET。越界 416、失配 412，以及匿名、跨主体、过期和撤权后的 403 均增加零次 GET |
| 联验后的数据库 | Flyway V13 已应用，来源 1 行、版本 1 行、播放计划 2 行（已撤权 1 行）。关闭脚本时 PostgreSQL 实例正常停止 |
| 默认实现回归 | 无 PG 的模拟 WebDAV 端到端通过。默认 Maven 测试按环境条件跳过两项 PG 用例 |

迁移属于 [M1 模块内资源](../../backend/guize-source-management/src/main/resources/db/migration/V13__create_local_m1_playback_state.sql)。MOD-DATA 后续统一搬入全局迁移目录，届时沿用原 SQL 和表结构。[启动说明](../../edge/ats/README.md) · [原始联验日志](test-results/wsl-r74-postgres-ats.txt) · [默认实现](test-results/wsl-r74-memory-webdav.txt) · [插件回归](test-results/wsl-r74-webdav-plugin.txt)。

## 第 75 轮播放器

在 WSL Ubuntu 上用无头 Chromium 151.0.7922.34 播放，通过本地 Java M1、OpenList v4.2.6 和 ATS 9.2.3 走实际回环链路。FFmpeg 7.0.2 生成了 32 秒、1,071,518 字节的 H.264 MP4。测试按相同 `X-Trace-Id` 对照 Chromium 收到的响应、ATS 请求日志及回环采集点原样转发的响应体，并逐字节比较源文件切片。

| 场景 | 浏览器实测 |
| --- | --- |
| 初次播放 | 签发 201，原生视频解码并推进播放时间。初始请求 `bytes=0-` 返回 206 和 `bytes 0-65535/1071518`，65,536 字节与源切片一致。 |
| 跳到中段 | 设置 `video.currentTime = 17.6` 后完成跳转。Chromium 发起新的 `bytes=557056-` 请求，ATS 返回 206 和 `bytes 557056-622591/1071518`，65,536 字节与源切片一致。 |
| 续签 | 短时测试授权到期前，用不同幂等键签发同一版本的新授权，恢复播放位置和播放状态。 |
| 撤销与跨主体 | 撤销当前授权后播放器暂停并清除媒体地址，显示「授权已失效」。非所有者查询版本收到 403，页面未签发计划或发起媒体请求。 |
| 过期 | 在浏览器挂起续签请求直至原授权到期。播放器暂停并清除媒体地址，显示「授权已失效」，没有再次请求续签。 |

Node 测试 7 项通过，涵盖计划校验、过期和续签时点、跳转钳制、错误提示和 Range 约束。原有 ATS 固定样本回归也通过。[播放器启动说明](../../player/README.md) · [浏览器日志](test-results/wsl-r75-browser.txt) · [播放截图](test-results/r75-browser.png) · [Node 测试及构建](test-results/r75-player-node.txt) · [ATS 回归](test-results/wsl-r75-ats-regression.txt)。

### GZ-013 剩余验收

- 正式部署中对接 IAM/OpenBao，验证实际用户、资产 ACL、凭据引用、step-up 与授权审计。
- 在正式部署链路复验浏览器播放、seek 与授权失效，并覆盖启用 ATS 缓存后的跨主体隔离，以及真实来源故障。
- 验证 AssetVersion/ACL、受限输入引用和可恢复 Task 的六帧流程交接。当前同步任务及其命令回执的状态随应用进程退出。
- 复核正式部署迁移与恢复、完成独立 Review、获批合入并办理 GZ-013 完成登记。


## ? 76 ?????? ATS ????

?????? PostgreSQL 16.16?OpenList v4.2.6 ? ATS 9.2.3 ?????? 1,664 ????? `bytes=16-63`????????????? ID?????????????

| ?? | ???? |
| --- | --- |
| ???? | ????????? RUNNING ??? TCP ????? SIGKILL ?????????????????????OpenList ?? PROPFIND 207?HEAD 500???????????????????? FAILED / SOURCE_UNAVAILABLE?PostgreSQL ???? 1??? 0??? 0? |
| ??????? | ?????????????????????? SUCCEEDED?? 1 ? OpenList ?? GET?PostgreSQL ? 1 ? AssetVersion? |
| ??????????? | ????? ATS ?? 503 / SOURCE_UNAVAILABLE?????? JSON????????? OpenList ?????? 206?48 ??????????? |
| ATS ???? | ATS ??????????????? TCP_HIT?? no-store ???????? TCP_MISS?trace ???????????????????? URL???? Range????? 206?403??? TCP_MISS??????? OpenList GET ?????????????????????? |

[??????](test-results/wsl-r76-fault-cache.txt)?? UTC ?????????ATS ??????OpenList ???????SQL ????????????[????](test-results/wsl-r76-regressions.txt) ? [?????????????](../../edge/ats/README.md)?

### ? 76 ??????

1. ??????? IAM/OpenBao?????????? ACL??????step-up ??????
2. ???????????????seek???????????????? ATS ?????????????
3. ????????? OpenList/WebDAV?AssetVersion/ACL??????????? Task??????????????????????
4. ??????????????????????????? GZ-013 ???

## 第 77 轮六帧交接与回滚

| 本轮验收 | 结果 |
| --- | --- |
| AssetVersion / 受限输入引用 | 只读 Java 服务提供版本、来源及来源对象 ID、rendition ID、长度、完整 SHA-256 和相对路径。引用限于 ID、SHA-256 和不透明句柄。Java 契约测试确认句柄不能用作会话或授权，跨主体无法读取版本和引用，拒绝路径未访问 WebDAV。真实 OpenList 上摘要与固定样本一致。 |
| 当前 ACL / Task 基础 | 测试覆盖主体和资产绑定、过期、撤权及签发重放，并验证同步失败原因和任务时间戳。同步状态和签发时间回执按进程保留。 |
| V13 回到 V12 | PostgreSQL 16.16 上执行 V1–V12、备份、应用 V13、恢复到隔离空库。恢复后 Flyway 校验通过，12 条版本和 checksum、V12 样本行及三张 V13 表的存在性与备份前一致。 |
| 版本数据回滚 | 同一资产误同步产生版本 2，其 206 返回不同的 48 字节。恢复应用库后，快照与误同步前一致。来源仍为版本 2 时旧授权返回 503。恢复原来源文件后旧授权及新签发均获 206，48 字节逐字节匹配原版，SHA-256 为 `ae340b55f25b5b7471ed064200c9cc9614058120e599f9193492ab2c6edf589d`。错误授权返回 403。 |

[第 77 轮范围与设计](round-77-context.md) · [启动与复跑](../../edge/ats/README.md) · [命令、库表快照、206 与退出码](test-results/wsl-r77-rollback.txt) · [WebDAV 回归](test-results/wsl-r77-regressions.txt)。
