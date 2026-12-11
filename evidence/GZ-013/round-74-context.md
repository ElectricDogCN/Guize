# GZ-013 第 74 轮 PostgreSQL 联验

沿用 [Issue #563](https://github.com/ElectricDogCN/Guize/issues/563)、现有角色、登记分支及 UTC 租约。实际主线基线为 `1c79ebe6`。输入是 #571 的 OpenList v4.2.6、ATS 9.2.3、固定 1,664 字节 MP4 和现有本地 M1 API。

- 目标与输出：默认运行内存实现。`postgres` profile 在一次性 PostgreSQL 实例上加载 M1 模块内 Flyway 迁移，从 V13 开始，持久化 `source.data_sources`、`asset.asset_versions`、`asset.playback_plans`。M1 的同步命令、执行器和任务历史继续使用当前进程内实现。
- 写范围：MOD-SOURCE 和 MOD-ASSET 的模块代码、依赖及测试，MOD-EDGE 启动脚本和说明、`tests/e2e/m1/`、本任务 Evidence。迁移资源位于 MOD-SOURCE 的本地 M1 应用类路径。各模块通过原有应用接口协作并各自写入拥有的 Schema。MOD-DATA 后续统一收编迁移，届时原 SQL 文件原样搬入全局目录。
- 关联输入：[Task Spec](../../specs/tasks/GZ-013.md)、[资产模型 ADR](../../adr/0004-asset-source-version-rendition-replica.md)、[WebDAV ADR](../../adr/0009-alist-openlist-webdav-only.md)、[OpenAPI V1 语义](../../specs/contracts/openapi/semantics.md)、[既定验收判定](m1-acceptance.md)。
- 验收：来源登记键、同一来源内容版本和播放签发键可持久回放。不同输入冲突，非所有者、过期、撤权请求均拒绝。重启实例后保持来源与版本标识。真实 OpenList 经 ATS 播放同一固定 Range，授权和拒绝的回源 GET 增量仍符合第 73 轮判定。
- 验证：`bash edge/ats/m1-local-up.sh --postgres` 同时运行 PG 集成测试和 PG + OpenList + ATS 联验；默认构建和模拟联验单独复跑。登记分支运行官方 CI。
- 风险和回滚：本地 PostgreSQL 只监听回环地址，桩凭据和签名材料临时生成，测试退出后清理。PG 实例和持久授权需要相同的签名材料及来源绑定才能跨应用进程复用。回退到默认 profile 即恢复内存运行，隔离 PG 数据可保留供复查。正式环境迁移、权限策略和生产部署属于后续验收。
