# GZ-013 第 73 轮任务上下文

Issue #563，2026-12-12（Asia/Shanghai）。当前实际 main 为 `26fb73f61c3dd6f2dbfbb8469dc7690a6ebce564`，#570 已交付应用及回环模拟 WebDAV 切片。任务为 `in_progress`，沿用登记分支及 2026-12-17T10:25:06Z 租约。

- 目标与输入：用真实 OpenList v4.2.6 Linux amd64、本机磁盘样本、ATS 9.2.3 和已有 M1 Java 应用验证授权 Range。采用现有 1,664 字节 MP4，整件 SHA-256 为 `8ee4194c28b66157ede3b8d434b5c37b9205368e4989bef20b37dc23627eaf5a`，范围为 `bytes=16-63`。
- 范围与输出：`edge/ats/` 配置及复跑入口、`tests/e2e/m1/` 联验、`evidence/GZ-013/` 原始结果及交接。使用 MOD-EDGE 的已有路径所有权及应用的本地运行时，不涉及数据库表、迁移、正式凭据或生产配置。
- 需求、设计和契约：[Task Spec](../../specs/tasks/GZ-013.md)、[WebDAV ADR](../../adr/0009-alist-openlist-webdav-only.md)、[缓存设计](../../docs/08-cache-and-storage-lifecycle.md)、[界面操作映射](../../specs/ui/ui-contract-v1.yaml)及既有 OpenAPI V1。
- 成功判定：真实登记、同步及签发；经 ATS 获得精确 206、Content-Range、样本字节和 SHA-256；匹配 If-Range 返回 206，失配返回 412；越界 416；同 URL 跨主体、匿名、过期和撤权均 403。每次授权范围读取在 OpenList 日志产生一次 GET，每次拒绝的 GET 增量为零。ATS 日志记录进出 Range/If-Range、响应状态及缓存结果。缺少任一实测条件为本轮失败。
- 验证：由本地启动脚本构建并运行联验，保留实际命令输出；运行原模拟用例及范围检查，并在登记分支发起官方 CI。
- 风险与回滚：三进程仅绑定回环，ATS 关闭缓存；凭据按次生成，只归档指定日志字段。脚本退出时结束自己的进程并清理临时目录。集成回退由负责人批准后回退本轮提交。
