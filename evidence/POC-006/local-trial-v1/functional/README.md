# POC-006 本地同步联试

固定源码 `2dc220b8009d35a05acca4269830d50c20378d19`，范围 `GENERIC_OPENLIST_SANDBOX`。实际执行从 2026-12-01 10:26:42 UTC 到 10:26:44 UTC。使用原版 OpenList v4.2.6 和独立 PostgreSQL 16.15 Unix socket。12 个既有 Flyway 迁移全部应用和校验。固定样本 A 为 32,768 字节，两个文件属于合成目录；样本 B 用于确认对照目录完整。

试验先从已迁移空模板创建两个独立测试库。使用 `provision_openlist.py` 生成回环资源和专用只读账号。用 `run_local_sync.py` 绑定样本清单摘要。第一个库按顺序执行 `checkpoint`、`ingest`、`ingest`。第二个库先 `ingest`，移走沙箱的试验来源副本，再执行 `reconcile`。执行结果固定到独立结果文件。对照发现检查点、恢复、重放和资料保留，最后恢复这份试验副本并复算 SHA-256。

联试实际产生五份原始结果。三个真实 HTTP 200 读取的长度和 SHA-256 相同。首次发现后，检查点从 1 续接到 2，重放推进到 3，逻辑资产、版本和关联保持一份。目录确认已移除试验副本后，实际数据库返回 `source_unavailable`，保留先前的资产、版本和关联。[固定结果](verified-result.json) · [原件摘要](SHA256SUMS)

资格状态仍由现行 POC 验收流程判定。专项故障和原始 HTTP 验收各自记录。
