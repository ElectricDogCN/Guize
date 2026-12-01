# POC-006 本地 OpenList 同步验证

此实验消费 POC-PROTOCOL-V1，在 `GENERIC_OPENLIST_SANDBOX` 范围验证来源同步。适配器通过回环 WebDAV 只读列举和读取合成文件。实验编排通过测试 PostgreSQL 检查点和资产契约验证持久状态，适配器无需连接数据库。使用 OpenList 列表 API 的对照仅供本地证据采集。

## 执行顺序

1. 核对固定发布包、两个合成样本及独立的隐私、许可证、样本和执行批准。
2. 创建独立 OpenList 数据目录和 PostgreSQL Unix socket 实例，用既有迁移建库。
3. 对照 WebDAV 鉴权、目录列表、真实读取和原始摘要。采集同一批样本的 OpenList API 列表及分页证据。
4. 在回环试验中验证限流、上游错误、断连、测试授权到期、中断后从检查点恢复、重复重放和来源删除。核对每次尝试的时间、响应、逻辑对象、提交的检查点与最终资产状态。
5. 停止独立试验进程，保留固定输入、原始结果与回滚记录。生产百度云接入另行验收。

连接器边界遵循 [ADR-0009](../../adr/0009-alist-openlist-webdav-only.md)。固定指标和记录要求见 [POC-006 计划](../../specs/poc/plans/POC-006.yaml)。

`run_local_sync.py` 从批准的样本清单摘要、回环 WebDAV 地址和独立 PostgreSQL socket 读取输入。先执行 `checkpoint` 保存发现进度，再用 `ingest` 读取和重放，来源副本删除后用 `reconcile` 比较完整目录。每次调用指向不同的结果文件，输出读取摘要、真实重试时间以及数据库前后状态。
