# POC-006 本地 OpenList 同步验证

此实验消费 POC-PROTOCOL-V1，在 `GENERIC_OPENLIST_SANDBOX` 范围验证来源同步。适配器通过回环 WebDAV 只读列举和读取合成文件。实验编排通过测试 PostgreSQL 检查点和资产契约验证持久状态，适配器无需连接数据库。使用 OpenList 列表 API 的对照仅供本地证据采集。

## 执行顺序

1. 核对固定发布包、两个合成样本及独立的隐私、许可证、样本和执行批准。启动正式本地试验前，按下文运行资格输入预检。
2. 创建独立 OpenList 数据目录和 PostgreSQL Unix socket 实例，用既有迁移建库。
3. 对照 WebDAV 鉴权、目录列表、真实读取和原始摘要。采集同一批样本的 OpenList API 列表及分页证据。
4. 在回环试验中验证限流、上游错误、断连、测试授权到期、中断后从检查点恢复、重复重放和来源删除。核对每次尝试的时间、响应、逻辑对象、提交的检查点与最终资产状态。
5. 停止独立试验进程，保留固定输入、原始结果与回滚记录。生产百度云接入另行验收。

连接器边界遵循 [ADR-0009](../../adr/0009-alist-openlist-webdav-only.md)。固定指标和记录要求见 [POC-006 计划](../../specs/poc/plans/POC-006.yaml)。

`run_local_sync.py` 从批准的样本清单摘要、回环 WebDAV 地址和独立 PostgreSQL socket 读取输入。先执行 `checkpoint` 保存发现进度，再用 `ingest` 读取和重放，来源副本删除后用 `reconcile` 比较完整目录。每次调用指向不同的结果文件，输出读取摘要、真实重试时间以及数据库前后状态。

归档时，`run_local_sync.py` 与 `run_source_fault.py` 使用 `--evidence-identity`。证据中的来源 ID 来自实际数据库行 `src_poc006`，对象 ID 来自已持久化的 `provider_object_id`（`poc006-sample-a`），与 OpenList 原生读事件一致。版本来自已验证内容的 `sha256:` 摘要。资产、对象关联和检查点仍由一次数据库快照读取。在每次正式实验的全新数据库中启用证据模式。

集成夹具通过 `provision_fixture(..., headless=True)` 在独立 Linux 回环命名空间启动，并在退出上下文时停止所启动的进程。返回的轮换回调只用于这个合成只读账号，保留账号权限，最多执行一次。正式验证先留存当前凭据的成功读取，再轮换凭据，最后留存同一旧凭据的一次普通读取结果以及服务端拒绝事件。回执仅保留受控凭据引用和轮换时间。

## 分页证据

用 `provision_openlist.py --directory-listing` 在独立实例准备 `/fixture-pagination` 的两个合成目录，同时保留同步使用的 `/fixture`。目录的内容和修改时间由固定样本清单决定。

`capture_openlist_listing.py` 接受协议中的单页请求，用 `GUIZE_POC006_READER_FILE` 指向仓库外的测试账号配置。对 `/fixture-pagination` 执行两轮完整分页，每轮以独立的 `--request`、`--response` 和 `--stderr` 路径采集两页。采集器用 POC 原生 HTTP 解析器核对响应，只有符合固定目录形状的响应才保留原始字节。

采集器默认核对固定原发行包的 SHA-256。使用另经批准的观测构建时，把二进制摘要以 `--openlist-sha256` 写入本次资源政策的采集参数。启动工具核对实际二进制，采集工具在登录前核对同一次启动回执。

另对 `/fixture` 执行两轮文件分页，通过 `--file-metadata --manifest` 记录列表实际返回的名称、字节数、修改时间，以及对应的固定样本版本和响应摘要。记录保留签名是否存在，签名值留在内存中。目录原件和文件元数据分别归档，实际文件内容仍由 WebDAV 读取验证。

## 读取鉴权证据

`capture_openlist_authentication.py` 由实验编排调用。它只对已固定的 OpenList 回环服务请求 `/dav/fixture/listing-a.bin`，输出本次的非秘密请求记录、可留存的原始 HTTP 响应及实际客户端进程和计时。环境变量 `GUIZE_POC006_AUTH_INTENT_FILE` 指向当次请求范围，`GUIZE_POC006_READER_FILE` 指向仓库外的合成账号。账号值只用于本次请求。

`assemble_openlist_authentication.py` 将同一实际请求的响应与服务端鉴权、来源读取和对象读取事件关联，验证本机时钟顺序及样本的长度和摘要，再生成现行 POC 协议记录。离线测试覆盖正常读取、匿名拒绝及固定合成无效凭据拒绝的记录格式。正式验收仍需在同一批准窗口实测并归档鉴权、分页、故障和同步重放。

## 维护性评价

先固定审查人、评分判据、版本和各项来源文档的 Git 身份与摘要。`record_openlist_assessment.py` 将审查人对 API、SDK、版本和支持四项中任一项的书面结论，转成 POC 协议的结构化输出。工具核对已批准的政策摘要和文档字节，再写入当次评价时间。评分由审查人作出。

记录工具读取已批准的本地范围和执行上下文，并复用 `assessmentExecution` 中的评价器、审查人和版本，以及 `criteria` 中各项的文档顺序与摘要。审查记录固定 `reviewerId` 和 `policySha256`，四项结论共用其 `judgments` 列表，每项记录 `criterionId`、`disposition` 和 `rationale`。文档、政策、审查记录和输出均使用 POC-006 证据目录内的仓库相对路径。正式执行还需绑定实际批准窗口和所选结果目录。[维护性输出定义](../../specs/poc/program.schema.yaml)

## 正式本地试验的启动前预检

`check_local_qualification_inputs.py` 在启动服务前检查已批准的本地 profile、维护性评分范围、14 项计划环境值和四项固定文档。它复用现行证据扫描器。有文件缺失、摘要不符或扫描标记时，保留原件并按原流程处理。预检只读输入，不启动服务、不生成批准或实测结论。执行后仍按现行流程核验原始结果、实际环境、执行窗口和正式资格。

运行时传入所选 attempt 目录、该目录内的 profile 与资源配置、计划环境 JSON 和 UTC 计划开始时间。计划环境 JSON 只包含 [POC-006 本地计划](../../specs/poc/plans/POC-006.yaml)的 `captureBeforeExecution` 字段。

```text
python -B poc/POC-06-baidu-cloud/check_local_qualification_inputs.py --slot SLOT --profile-configuration PROFILE_REF --resource RESOURCE_REF --environment ENVIRONMENT_JSON --start-at UTC_START
```
