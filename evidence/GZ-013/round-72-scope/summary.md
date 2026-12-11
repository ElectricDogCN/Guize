# GZ-013 第 72 轮 M1 本地纵切片

[任务 #563](https://github.com/ElectricDogCN/Guize/issues/563) 沿用 [激活 PR #569](https://github.com/ElectricDogCN/Guize/pull/569) 合入后的主线 `b203684151ac1b8268687050c53d5e0654286a94`、分支 `chore/GZ-013-m1-webdav-playback` 和现有租约。目标是在 WSL 运行可复现的 WebDAV 登记、同步、资产版本查询、ACL 签发和 Range 撤权闭环，并将结果提交独立审查。

## 首次同步

- **契约缺口**。任务状态的 `inputVersionId` 应为可空，由契约负责人后续修订。[任务 Schema](../../../contracts/openapi/common/schemas.yaml)
- **临时处置**。使用合法格式的哨兵 `ver_00000000000000000000000000000000` 表示无输入版本，集中定义于任务响应映射。业务状态仍以空值表达无输入版本，哨兵不会进入资产目录或媒体授权。契约可空后在这处映射一次性撤除。

## 实施边界

本轮走显式启动的回环 M1 实例。运行者固定 WebDAV endpoint、根目录和绑定的引用，插件进程按该配置取凭据。登记和任务响应均不返回凭据。M1 播放计划签发暂放资产目录，供 MOD-MEDIA 承接时迁移。源管理启动入口装配各模块的公开接口。独立插件处理真实 DAV 发现、版本钉扎和字节读取。首批验收使用受控的单文件 WebDAV 样本，独立于生产数据。

本轮模拟状态留在进程生命周期内。PostgreSQL 持久化、正式 IAM、OpenBao、审计和真实 ATS 缓存链路仍需单独联验。启动、路由和环境配置限于已登记模块及本地测试。契约、bootstrap、迁移、治理及生产配置保持基线。回滚方式是停止隔离服务并回退实现提交。测试不接触外部正式数据。

依据 [M1 任务](../../../specs/tasks/GZ-013.md)、[V1 需求](../../../specs/requirements/v1/requirements.yaml)、[模块所有权](../../../specs/designs/module-ownership.yaml)、[资产身份 ADR](../../../adr/0004-asset-source-version-rendition-replica.md) 和 [WebDAV ADR](../../../adr/0009-alist-openlist-webdav-only.md)。[验收固定输入](../m1-acceptance.md) · [验证命令](../commands.txt)
