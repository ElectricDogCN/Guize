# POC-007 第 62 轮激活与本地资格复验

[Issue #315](https://github.com/ElectricDogCN/Guize/issues/315) · [恢复登记](reservation-resume.md) · [本轮命令与输出](test-results/round-62-offline.txt)

## 任务上下文

以实际主线 `21256e72baca09f2b66008b0e1b57c8e0a665477` 承接 [登记 PR #556](https://github.com/ElectricDogCN/Guize/pull/556)。任务、Program 的 Task 和 POC 条目、Active Work 同步进入 `in_progress`，本阶段由 `implementer` 承接。登记分支、角色和截至 2026-12-16 18:16:18 UTC 的租约沿用。交付范围为三份治理元数据、本报告、交接和离线记录。主线审批后方生效。

POC-007 使用 GZ-010 已完成的 POC-PROTOCOL-V1，涉及 MOD-EDGE 与 MOD-DEPLOY 的隔离回环验证，无数据库表变更，无对外发布或生产配置变更。复验按 REQ-V1-0003、REQ-V1-0008、ADR-0015、既有 POC-007 计划和执行、结果 Schema。正式结果索引与 GZ-013 的依赖判断沿用当前主线。本轮验收为同一候选的元数据门禁、七项证据判断和官方 CI。主要风险是历史资格拒绝及正式归档的发布资格。合入前可撤回 PR，合入后按本任务正常生命周期处理回退或释放租约。

## 七项复验

| 项目 | 状态 | 本轮证据与结项缺口 |
| --- | --- | --- |
| 1. 源码归属与历史资格 | **已复核，现行主线门禁拒绝** | 固定源 `e12c0bca286d8ca85817f6467a83191b44068f72` 可达实际主线，且 21 项审批 Git 输入在固定源全部通过摘要复算。当前主线有 19 项匹配，变化为校验器及 `program.schema.yaml` 新增的 POC-004 HTTP 416 诊断结构。播放实现树、ATS Range 模块树、本任务计划、执行与结果 Schema 相同。实际主线通用资格检查退出 1，首条未识别的元数据边为 `a02fedcc3359e6dfff68aee6de06075d4f1818c0` → `80d6d4ca8ad25c4b8abf3f4334c11387933c26cf`，含 14 个 GZ-031 登记路径。共 503 条候选历史边。精确原始源码上的私有 profile 门禁此次复验退出 0。 |
| 2. 执行身份、命令、资源与批准 | **已复核** | 本地从独立批准原件复算提案及批准摘要。独立审核人与执行人分离，批准于 2026-11-27 11:49:45 UTC，实际采集 11:56:05.120501–11:56:09.818078 UTC，位于批准的 11:56–12:01 UTC 窗口。已核对固定 commit/tree、两项资源绑定、样本、回执及现场控制台退出 0。15 份独立审查引用文件通过长度和 SHA-256 复算。 |
| 3. TLS、Range 与流式传输 | **已复核，进程 RSS 缺原件** | 在私有归档原地读取六份选定 TLS 原件与自签 `localhost` 证书，证书覆盖批准时间。Range 与匹配 If-Range 通过 TLS 1.3 返回 HTTP 206，`Content-Range` 为 `bytes 1024-131107/67108864`，各 130,084 字节。全量 200 与 67,108,864 字节，原始正文摘要与合成样本一致，64 段来源读取、单次峰值 65,536 字节。正式归档未找到独立进程 RSS 日志，现行 profile 对传输缓冲的校验已通过。 |
| 4. 授权、缓存与入口 | **已复核** | 正式原件中匹配 If-Range 命中缓存，来源请求增量为零。匿名、过期及跨用户均为 403，源读取为零。直连来源为 401，管理及 Worker 为 403。六条拒绝响应体均为空。选定访问原件通过精确源码的现有校验器。 |
| 5. 同窗口限流与清理 | **已复核** | 正式原始五条观测为 `206、206、206、206、429`，完成时间跨度 0.272964 秒，首请求开始到末次采集完成 0.276665 秒，五次无额外源读取。原生回执的播放网关已停止，原执行控制台记录隔离 OpenList 夹具已清理。Windows 首次正式失败包的 59 份原件长度与 SHA-256 全部匹配。 |
| 6. 结果记录与凭据扫描 | **已复核私有结果，正式索引待办** | 逐项读取 73 份选定正式原件，共 135,918,795 字节，长度、SHA-256 和原校验器凭据扫描均通过。八项派生测量全部为真，私有原执行、结果、配置与索引通过固定源 `--require-results`。本轮实际主线命令因缺少正式 profile 索引退出 1。发布资格需先解决历史门禁，再审查正式结果与索引。 |
| 7. 交付证据 | **已复核激活候选，正式交付待办理** | 本次的交付证据为本报告、命令回执与同头官方 Governance Gate。结项仍需正式结果 PR 的完整 CI、独立审核、实际主线复验、Completion 账本与租约释放。 |

[固定实测回执](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7217765844) · [私有归档历史核验](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7218209702) · [Windows 首次失败](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7216460836) · [历史诊断](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7378312661)

## 最小复验与重跑清单

1. **复用已复验的原档案。** 固定源上原私有工作树与原始采集目录仍可只读访问。现有批准、命令、实际原件、清理回执与八项结果已通过本轮核对。最终公开交付时，按独立结果审查核定可登记的凭据安全原件，复算并对比原清单。另存核对输出时可使用 `python -B poc/POC-07-public-network/assemble_access_execution.py "$capture" "$metadata" "$check_output" --evidence-root "$archive_root"`，从原始采集目录读原件。
2. **处理源码归属。** 以届时实际主线和固定原档案复验历史资格，保留各边的结果。若旧档案无法在现行规则下取得资格，先由 Owner 决定走独立治理准入或按当前已准入的实际主线新采集。仅在原件不可用、受测输入变化或选择新采集路径时执行下一项。新采集使用新的事前批准和执行记录。
3. **需要补采时跑一次联合采集。** 使用隔离 Linux 原生磁盘上的已登记检出、Python 3、OpenSSL 及固定 Linux amd64 OpenList v4.2.6。OpenList、播放和资源入口各用批准的回环端口。OpenList 使用一次性数据目录和两条只读合成挂载。先校验 64 MiB 固定样本、独立 Worker 合成样本、OpenList 构建、`localhost` 自签 TLS、Grant 时间和三条资源访问身份。获得针对精确 Git 源、实参、资源和 UTC 窗口的独立事前批准，再在该窗口内启动联合采集。凭据经私有标准输入传送，证书私钥单独保管。采集结束后回收进程、端口和临时配置，记录回收结果。下列变量取自该次批准，输出指向此前不存在的证据目录。

```bash
python -B poc/POC-07-public-network/verify_fixture.py "$fixture"
sha256sum "$openlist_binary" "$output_fixture" "$certificate"
openssl x509 -in "$certificate" -noout -dates -ext subjectAltName
"$openlist_binary" server --data "$isolated_openlist_data"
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
| 私有原件与签核 | 本轮已复验。正式提交前的可发布原件整理和复算约 20–45 分钟。 |
| 完整复验历史资格 | 30–60 分钟做诊断和复算。若固定档案仍拒绝，需判定是否走新的获准执行，治理修复需另行确定范围与工期。 |
| TLS/Range、授权、限流和清理 | 本轮已复验。单独进程 RSS 未留档，保留这一记录限制。 |
| 必须联合补采时准备、校准、采集和清理 | 45–90 分钟，另计独立批准等待。一次实际采集在批准窗口内完成。 |
| 八项结果、原件和凭据扫描已在私有归档复验。正式结果与索引发布 | 30–60 分钟，另计独立审查等待 |
| 结果 PR、实际主线及结项门禁 | 每次官方 CI 约 15–30 分钟，另计 Owner 合入和独立审查等待 |

本轮停止点为激活 PR 的官方 CI 完成。后续由独立审核人核对离线证据的来源和缺口，集成人根据 Owner 决定处理激活合入。原始实验复验与正式结果交付可沿该交接推进。
