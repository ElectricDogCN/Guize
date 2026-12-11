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
