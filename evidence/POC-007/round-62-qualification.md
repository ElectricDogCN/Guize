# POC-007 第 62 轮激活与本地资格复验

[Issue #315](https://github.com/ElectricDogCN/Guize/issues/315) · [恢复登记](reservation-resume.md) · [本轮命令与输出](test-results/round-62-offline.txt)

## 任务上下文

以实际主线 `21256e72baca09f2b66008b0e1b57c8e0a665477` 承接 [登记 PR #556](https://github.com/ElectricDogCN/Guize/pull/556)。任务、Program 的 Task 和 POC 条目、Active Work 同步进入 `in_progress`，本阶段由 `implementer` 承接。登记分支、角色和截至 2026-12-16 18:16:18 UTC 的租约沿用。交付范围为三份治理元数据、本报告、交接和离线记录。主线审批后方生效。

POC-007 使用 GZ-010 已完成的 POC-PROTOCOL-V1，涉及 MOD-EDGE 与 MOD-DEPLOY 的隔离回环验证，无数据库表变更，无对外发布或生产配置变更。复验按 REQ-V1-0003、REQ-V1-0008、ADR-0015、既有 POC-007 计划和执行、结果 Schema。正式结果索引与 GZ-013 的依赖判断沿用当前主线。本轮验收为同一候选的元数据门禁、七项证据判断和官方 CI。主要风险是历史资格拒绝及私有原件取回。合入前可撤回 PR，合入后按本任务正常生命周期处理回退或释放租约。

## 七项复验

| 项目 | 状态 | 本轮证据与结项缺口 |
| --- | --- | --- |
| 1. 源码归属与历史资格 | **已复核，门禁拒绝** | 固定源 `e12c0bca286d8ca85817f6467a83191b44068f72` 可达实际主线。播放实现树、ATS Range 模块树、POC-007 计划、执行与结果 Schema 的 Git 对象一致。按现行归档工具在四个共享目录和文档的选择规则复算时，差异只有 `program.schema.yaml` 中新增的 POC-004 HTTP 416 诊断结构。现行 POC-007 通用资格检查退出 1，首条未识别的元数据边为 `a02fedcc3359e6dfff68aee6de06075d4f1818c0` → `80d6d4ca8ad25c4b8abf3f4334c11387933c26cf`，涉及 14 个 GZ-031 登记路径。本轮共有 503 条候选历史边，正式资格仍待通过。 |
| 2. 执行身份、命令、资源与批准 | **缺原件** | 源提交上的独立角色修订可核对。历史回执记载事前批准窗口为 2026-11-27 11:56–12:01 UTC，采集为 11:56:05.120501–11:56:09.818078 UTC。现存同 SHA 的演练提案显式未获批准，另有可读取的初次 Windows 失败包。仍需同一次 Linux 实测的独立批准、执行命令与退出回执、资源和样本绑定、环境以及证书。 |
| 3. TLS、Range 与流式传输 | **已复核预检，正式实测缺原件** | 重读 2026-11-26 联合预检的 14 对 HTTP 响应和响应体。Range 和匹配 If-Range 各 206 与 130,084 字节，后者使用缓存。全量 200 与 67,108,864 字节，复算摘要与固定样本一致，回执载有 64 段覆盖及 65,536 字节读取峰值。仍需 11 月 27 日同窗口的公开信任证书、TLS 进程与输出、Range 头和响应、分段及内存原件。原件无法恢复时需重跑。 |
| 4. 授权、缓存与入口 | **已复核预检，正式实测缺原件** | 预检的匿名、过期和跨用户各为 403、空正文和零源读取。直接来源为 401、管理及 Worker 各为 403，三条拒绝均为空正文。正式原件需绑定请求、Grant、授权与缓存事件及源读取。 |
| 5. 同窗口限流与清理 | **已复核预检，正式实测缺原件** | 旧联合预检回执为 0.1320206 秒内 `206、206、206、206、429`，固定窗口 1.25 秒，五次新增源传输均为零。Windows 首次正式失败包 59/59 文件的字节数与 SHA-256 已独立复算。该次记录保留为失败。仍需 11 月 27 日成功实测的五条原生逐请求时间、同窗口关联、源读取和清理回执。 |
| 6. 结果记录与凭据扫描 | **缺原件** | 历史回执报告采集、组装均为 0，生成八项派生测量并通过当时的私有冻结门禁。实际主线上的正式 `--require-results` 检查退出 1，缺少选定 profile 索引。需要私有执行、结果、配置、独立批准及完整原件清单，逐项做长度、SHA-256 与凭据扫描，再完成独立结果审查和正式索引。 |
| 7. 交付证据 | **已复核登记，正式交付待办理** | 本候选的交付证据为本报告、命令回执与同头官方 Governance Gate。结项仍需正式结果 PR 的完整 CI、独立审核、实际主线复验、Completion 账本与租约释放。 |

[固定实测回执](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7217765844) · [私有归档历史核验](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7218209702) · [Windows 首次失败](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7216460836) · [历史诊断](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7378312661)

## 最小复验与重跑清单

1. **先恢复固定正式归档。** 从原私有归档取回批准、采集及组装命令和退出记录、资源和环境、证书公钥、原始 HTTP/TLS、结果及清理记录。一并取回原清单和独立核验摘要。只读复算清单，按命令回执关联样本、时间、进程、请求与追踪号。确认授权拒绝和限流对应零额外源读取。保持同一次采集的所有绑定。执行 `python -B poc/POC-07-public-network/assemble_access_execution.py "$capture" "$metadata" "$check_output" --evidence-root "$archive_root"` 写到单独的核对位置，与原执行记录比较。组装器会重读原件和访问观测。保留历史失败包。
2. **先解决作品归属。** 使用实际主线与原执行记录，以现行校验器取得完整历史资格。保留各历史边的结果和拒绝。若其仍拒绝旧归档，在当前已获准的实际主线、全新事前批准窗口执行下一项。以新采集接续资格时采用新执行记录和批准。
3. **需要补采时跑一次联合采集。** 使用隔离 Linux 原生磁盘上的已登记检出、Python 3、OpenSSL 及固定 Linux amd64 OpenList v4.2.6。OpenList、播放和资源入口各用批准的回环端口。OpenList 使用一次性数据目录和两条只读合成挂载。先校验 64 MiB 固定样本、独立 Worker 合成样本、OpenList 构建、`localhost` 自签 TLS、Grant 时间和三条资源访问身份。获得针对精确 Git 源、实参、资源和 UTC 窗口的独立事前批准，再在该窗口内启动联合采集。凭据经私有标准输入传送，证书私钥单独保管。采集结束后回收进程、端口和临时配置，记录回收结果。下列变量取自该次批准，输出指向此前不存在的证据目录。

```bash
python -B poc/POC-07-public-network/verify_fixture.py "$fixture"
sha256sum "$openlist_binary" "$output_fixture" "$certificate"
openssl x509 -in "$certificate" -noout -dates -ext subjectAltName
openlist server --data "$isolated_openlist_data"
```

在独立终端运行 OpenList，按已批准资源配置准备并核验两条只读挂载，确认三路监听均为回环。由受控凭据输入进程提供 playback、management 和 worker 三项临时身份，执行：

```bash
/usr/bin/time -v python -B poc/POC-07-public-network/run_local_access_replay.py \
  --fixture "$fixture" --output-fixture "$output_fixture" \
  --origin-port "$origin_port" --playback-port "$playback_port" --resource-port "$resource_port" \
  --certificate "$certificate" --certificate-key "$private_key" --output "$capture" \
  --cache-first 1024 --cache-last 131107 --request-limit 4 --window-seconds 1.25 \
  --grant-schedule "$grant_schedule" --native-transport --transport-context "$transport_context" \
  < "$private_identities"
python -B poc/POC-07-public-network/assemble_access_execution.py "$capture" "$metadata" "$execution_record"
python -B specs/poc/check_program.py --task POC-007 --base-ref "$base" --profile local-v1 --poc POC-07 --require-results
```

同一次采集需保存范围与完整流两类原件、各边界拒绝和限流的关联原件、单次读取峰值和进程 RSS、命令与退出码、部署前后监听、进程和临时目录回执。公开信任证书与输出路径使用证据根内的相对路径。完成八项测量和原件扫描，取得独立结果审查后提交正式结果和索引。公网 IPv6、DDNS、高端口、Tunnel/CDN 及大文件外部测试沿用生产验收。

## 剩余时间估算

| 待办 | 估算 |
| --- | --- |
| 找回私有正式原件与签核，核对执行身份、资源和批准时间 | 20–45 分钟，到手后计 |
| 完整复验历史资格 | 30–60 分钟做诊断和复算。若固定档案仍拒绝，需判定是否走新的获准执行，治理修复需另行确定范围与工期。 |
| 原件齐全时复验 TLS/Range、授权、限流和清理 | 30–60 分钟 |
| 必须联合补采时准备、校准、采集和清理 | 45–90 分钟，另计独立批准等待。一次实际采集在批准窗口内完成。 |
| 八项结果、原件完整性和凭据扫描、结果索引 | 30–60 分钟，另计独立审查等待 |
| 结果 PR、实际主线及结项门禁 | 每次官方 CI 约 15–30 分钟，另计 Owner 合入和独立审查等待 |

本轮停止点为激活 PR 的官方 CI 完成。后续由独立审核人核对离线证据的来源和缺口，集成人根据 Owner 决定处理激活合入。原始实验复验与正式结果交付可沿该交接推进。
