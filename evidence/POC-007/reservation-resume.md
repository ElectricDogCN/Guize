# POC-007 恢复登记

负责人决定先完成 POC-007，再启动 M1。[Issue #315](https://github.com/ElectricDogCN/Guize/issues/315) 跟踪本地 TLS、OpenList 与 Range 的正式结果。本轮将 POC-007 从 `blocked` 恢复为 `reserved`。已完成的 GZ-010 提供 `POC-PROTOCOL-V1`。本轮输出限于 Task Spec、Program Plan、活动登记和本任务证据。后续实验按原 [POC-007 计划](../../specs/poc/plans/POC-007.yaml) 执行。

## 恢复依据

[等待检查点](wait-checkpoints/61d0183ccbe26230c9b2286bdb0d28b2f96f9ae4.json) 保留了归档资格待审的原因。固定源码 `e12c0bca286d8ca85817f6467a83191b44068f72` 已于独立事前批准的 2026-11-27 11:56–12:01 UTC 窗口完成 64 MiB 的本地 TLS、OpenList 和 Range 实测。采集与结果组装均退出 0。私有结果通过当时的冻结协议检查。原实测与批准继续作为后续复验输入。[实测回执](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7217765844) · [私有归档核验](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7218209702)

使用 `git rev-parse <commit>:<path>` 对比实测源码与登记基线 `97a7f1d4c7c41bacca3fa59acdebf6aef14a96e4`，以下对象一致。用 `git merge-base --is-ancestor e12c0bca 97a7f1d4` 验证源提交可达，退出 0。完整输入和逐边资格仍待复验。[最近一次历史诊断](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7378312661)

| 路径 | 共同 Git 对象 |
| --- | --- |
| `poc/POC-07-public-network` | `c9124fc342b30833f696e612d5709ea840d22166` |
| `specs/poc/plans/POC-007.yaml` | `c43613fb3097da57dfe82a75d2c3ceaf6a685649` |
| `specs/poc/execution-record.schema.yaml` | `311cf7a04fe03af44a3e2b0bd6d80ebc4d2db848` |
| `specs/poc/result-record.schema.yaml` | `03d6d7ab3bded41ca5ccac5b82aaeb93d3a2abdc` |

## 结项所需的七项资格复验

1. **源码归属复验**。在届时实际 `main` 上逐项核对受测输入，并通过从 `e12c0bca` 到验收基线的完整 Git 历史资格检查。现有诊断仍有未通过的历史边。[最近一次历史诊断](https://github.com/ElectricDogCN/Guize/issues/315#issuecomment-7378312661)
2. **执行身份和批准绑定**。复核原样本、OpenList 构建、隔离资源、证书、执行命令和事前批准窗口，确保正式归档引用的是同一次实测。
3. **TLS、Range 和流式传输原件**。复核证书、TLS 回执、HTTP 状态与头、Range 和 If-Range 字节、64 MiB 全量摘要、分段源读取及内存记录。
4. **授权、缓存和入口边界原件**。复核匿名、过期、跨用户缓存隔离，以及直接来源、管理、Worker 产物入口的拒绝响应，核验无受保护正文和相应源读取记录。
5. **限流和清理原件**。复核同一 1.25 秒窗口的 `206、206、206、206、429` 逐请求时间、原始响应、零额外源读取及资源回收回执。保留首次 Windows 失败记录。
6. **正式结果和独立审查**。完成八项测量的结果记录及原件清单，复算字节数和 SHA-256，执行凭据扫描，取得独立结果批准，并提交正式结果索引。
7. **官方交付证据**。结果 PR 的完整官方 CI、合入后实际主线复验、Completion 记录和租约释放。

公网 IPv6、DDNS、高端口、Tunnel/CDN 和公网大文件验证仍由原生产验收承担。

## 登记验收与回滚

先验证 Task Spec、Evidence、差异范围和本次状态转换，再以登记 PR 同一 head 的三个官方 Governance Tests 分片为合入前检查。现有 `Governance Controls` 历史残留失败由负责人在实际结果可见后决定是否合入。历史归属仍是正式结果的第一项风险。共享 ADR 和结果索引的写入顺序为 `poc-results` 第 3 位。合入前可撤回候选，合入后按正常取消或阻塞流程释放本次租约。
