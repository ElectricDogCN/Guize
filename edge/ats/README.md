# GZ-013 本地 OpenList + ATS 联验

在 Ubuntu amd64 或 WSL Ubuntu 以普通用户从仓库根目录执行。需要 ATS 9.2、JDK 17 或 21、Maven 3.9、Python 3.11+、curl。安装 Ubuntu 的 `trafficserver` 软件包即可，启动器使用自己的临时 ATS 配置和端口。

```bash
sudo apt-get install -y trafficserver
python3 -m venv /tmp/guize-m1-venv
/tmp/guize-m1-venv/bin/python -m pip install -r requirements-governance.txt
PYTHON=/tmp/guize-m1-venv/bin/python bash edge/ats/m1-local-up.sh
```

启动器固定 OpenList v4.2.6 的 Linux amd64 发布包及 SHA-256。WSL 无法直接下载时，在宿主机下载同一发布包，再以 `M1_OPENLIST_ARCHIVE=/mnt/c/…/openlist-linux-amd64.tar.gz` 指定文件。若 Maven 不在 PATH，用 `MVN=/实际路径/bin/mvn`。版本来源见 [OpenList v4.2.6](https://github.com/OpenListTeam/OpenList/releases/tag/v4.2.6)。

脚本构建本地 M1 应用，默认使用内存状态，启动应用、OpenList 和 ATS 三个回环进程。OpenList 使用临时挂载、只读 WebDAV 用户及仓库内固定样本。ATS 仅映射 `/media/v1/`，配置禁用 HTTP 缓存及 Range 缓存查写。控制 API 直连应用，媒体请求经 ATS。响应 trace 串联 ATS 入站、转发及应用响应。OpenList 自身访问日志计数每次播放请求的回源 GET。配置及指定访问日志字段写到标准输出。测试结束时清理进程和临时数据。

## PostgreSQL 联验

准备 PostgreSQL 16 的服务器及客户端工具，再运行同一启动器。可用 `M1_PG_BIN` 指定 PostgreSQL 的 `bin` 目录。使用解包后的 Ubuntu 软件包时，可以用 `M1_PG_SHARE` 指定 `initdb` 所需的共享数据目录。

```bash
sudo apt-get install -y postgresql-16 postgresql-client-16
PYTHON=/tmp/guize-m1-venv/bin/python bash edge/ats/m1-local-up.sh --postgres
```

开关创建一次性 PostgreSQL 实例，以随机回环端口和 SCRAM 认证运行。Maven 在 `m1_test` 执行两项 PG 集成测试，应用使用 `--spring.profiles.active=postgres` 在 `m1_playback` 运行端到端。应用重启后用同一个数据库复查来源和资产版本。脚本最后核对 Flyway 版本、三张表的行数与撤权状态，再清理本地实例。默认构建在缺少 `GUIZE_M1_PG_TEST_URL` 时自动跳过这两项集成测试，官方 CI 无需外部数据库。

单独启动应用时，`GUIZE_M1_PG_JDBC_URL` 指向 `jdbc:postgresql://127.0.0.1:<port>/m1_<name>`，`GUIZE_M1_PG_USER` 指定数据库账号，`GUIZE_M1_PG_PASSWORD_FILE` 和 `GUIZE_M1_PG_SIGNING_KEY_FILE` 分别指向密码文件及 32 字节签名材料文件。跨进程复用需要保留相同的签名材料以及 WebDAV endpoint、root 和凭据引用。来源登记、版本和播放授权写入数据库，同步任务及其命令回执使用进程内状态。

从 V13 开始的 SQL 是 [M1 模块内迁移](../../backend/guize-source-management/src/main/resources/db/migration/V13__create_local_m1_playback_state.sql)。MOD-DATA 后续统一将该文件原样搬入全局 `data/migrations/`，表结构保持一致。本地联验回滚时结束启动器，或以默认 profile 重启以恢复内存实现。长久保留的本地 PG 实例在变更前保存 `pg_dump`，需要回退持久状态时恢复到另一个隔离数据库。正式部署联验见 [M1 验收](../../evidence/GZ-013/m1-acceptance.md)。配置项见 [ATS 9.2 records.config](https://docs.trafficserver.apache.org/en/9.2.x/admin-guide/files/records.config.en.html)。
