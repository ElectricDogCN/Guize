# GZ-013 预约交接

[Issue #563](https://github.com/ElectricDogCN/Guize/issues/563)。预约分支 `chore/GZ-013-reservation`，登记基线 `8063aae76e6d1382aaf496b2c20f6d2207a03ed9`，实施分支 `chore/GZ-013-m1-webdav-playback`。提交 SHA、命令退出码与官方 CI 产物以预约 PR HEAD 对应的 Actions 回执为准。[改动清单](changed-files.md) · [验证命令](commands.txt)。

Coordinator 与 Implementer 为 `/root`，Reviewer 为 `/root/independent_review`，Integrator 为 `ElectricDogCN`。UTC 租约 `2026-12-10T10:25:06Z` 至 `2026-12-17T10:25:06Z`，共 168 小时。W12 集成顺序 1，策略 `merge`，无共享路径。Task Spec v2、Program 和 Registry v1，消费版本见 [Task Spec](../../specs/tasks/GZ-013.md)。

实际登记基线的五项直接前置均为 `completed`。GZ-012 提供工程骨架，POC-003 提供 ATS Range 与缓存键实测，POC-005 提供 OpenList 样本与发现成本证据，POC-007 提供本地播放路径与 Range 证据，GZ-036 提供已交付 WebDAV 插件。登记前活动任务为 POC-008（review）与 OPS-057（reserved），容量 2/3、高风险 0/1。登记候选为 3/3、高风险 1/1。

## 实施与失败路径

| 链路 | 成功判定 | 失败判定 |
| --- | --- | --- |
| 真实 OpenList/WebDAV | 接入 GZ-036，探测固定 OpenList 构建，完成有界目录发现、版本元数据和受限字节读取 | 来源不可达、鉴权失败及 ETag 漂移时按契约上报，且不提交部分结果 |
| AssetVersion | 归一来源对象、逻辑资产和内容版本，重复同步幂等，版本变化生成可追踪记录 | 重放不增加副本或版本，冲突或部分失败不留下不一致的资产、任务及事件 |
| ACL 播放授权 | 在读取前核验 ACL，发放与主体和版本绑定的受限授权 | 无权、过期或撤销时拒绝，跨主体请求不得取得缓存中的媒体内容 |
| ATS Range 播放 | 校验 206、Content-Range、实际返回字节与固定版本一致，验证播放器 seek 及缓存命中 | 越界 416 校验响应，源故障与版本不匹配不交付错误字节，撤销后重试和缓存路径同样执行授权 |

M1 开跑前依据 [GZ-009 验收摘要](../GZ-009/summary.md) 和 [界面操作映射](../../specs/ui/ui-contract-v1.yaml) 固定构建、样本长度与摘要、主体和版本、Range 集合及预期成功／失败。用 `probeDataSource`、`syncDataSource`、`listSourceObjects` 对照来源，用 `listAssetVersions` 核验版本，用 `getAssetAcl`、`replaceAssetAcl`、`createPlaybackPlan`、`revokePlaybackGrant` 对照授权与撤销。ATS 字节请求另外留存原始响应及摘要。

预约 CI 通过后交独立 Reviewer 核对元数据与租约，再由 Integrator 提请批准。登记实际合入后，Implementer 从当时的 main 创建登记分支并激活，先落实 [首批文件与本地验证](follow-ups.md)。[风险与回滚](risks.md)。

## 第 72 轮实施交接

本轮实施基线是 `b203684151ac1b8268687050c53d5e0654286a94`，保留登记的任务、分支、角色和独占范围。使用既有 OpenAPI V1、任务及 WebDAV 契约。签发临时放在 MOD-ASSET，并按 [哨兵处置](round-72-scope/summary.md) 在任务响应映射中处理首次同步。

WSL 实测源码为 `0faed45c4fc17d229e62071092dffca80b7cb3bc`。Java 全量构建 11 项测试、WebDAV 7 项测试和本地端到端均返回 0。实施变更以 [变更清单](changed-files.md) 为准。本地端到端覆盖 202 重放、当前任务和资产版本 Schema、授权后 206、跨主体 403、越界 416、撤权和过期 403、来源变化及不可用。审查时对照 [固定验收条件](m1-acceptance.md)、[验证命令](commands.txt) 和 [原始结果](test-results/)。

Reviewer 在 PR 当前 HEAD 核验 WSL 原始输出、接口响应与现行契约、ACL 先于来源读取、撤销与失效，以及官方 Governance Gate 和 Language CI。Integrator 等待独立审查与人工批准。回滚时停止隔离实例，并在批准后回退实现提交。真实 OpenList、PostgreSQL、正式 IAM/OpenBao、ATS 与播放器联验仍属于 M1 收口。

## 第 73 轮真实 OpenList + ATS 联验交接

实测基线 `26fb73f61c3dd6f2dbfbb8469dc7690a6ebce564`，实施及测试源码 `94b23679903959a03e77b8badde2abd2491da9ac`。PR 使用注册分支 `chore/GZ-013-m1-webdav-playback`，角色、登记、契约和集成顺序沿用上文。实际文件限于 `edge/ats/` 启动配置和说明、`tests/e2e/m1/` 联验脚本和既有用例的复用，以及本任务 Evidence。[命令及退出码索引](commands.txt) · [验收与剩余项](m1-acceptance.md)。

Reviewer 复核当前 PR HEAD 的官方作业、[真实版本及原始结果](test-results/wsl-ats-e2e.txt)、同一 URL 的撤权及过期重放、对应的应用 trace 和 OpenList 零 GET 增量。Integrator 在独审及负责人批准后决定集成。回滚本地联验时退出脚本以清理三个进程及临时数据。无数据库迁移，批准后可直接回退本轮提交。

## 第 74 轮本地 PostgreSQL 交接

实际基线 `1c79ebe6f54114d9aa4c07c75a39d318fc2ce6d7`，实测源码 `fa4e76d6becdc1853770e4269f8dc5a5bbf6d754`。登记分支、角色、租约和契约延续。修改范围按 [本轮上下文](round-74-context.md)；迁移版本 V13，范围为本地 M1。数据库表由各自模块所有。正式全局迁移收编由 MOD-DATA 后续原样搬运文件。无共享写路径。

本地集成、联验及默认回归退出码均为 0。[验证命令](commands.txt) · [原始测试结果](test-results/wsl-r74-postgres-ats.txt) · [验收和剩余项](m1-acceptance.md)。

Reviewer 核验当前 PR HEAD 的官方作业、迁移位置和各模块写入路径，再对照日志检查重启前后版本唯一性、持久撤权和拒绝请求的零 GET 增量。Integrator 依独立 Review 和负责人批准决定集成。退出启动器清理一次性实例，切回默认 profile 使用内存。持久化本地实例回退时保留数据库或恢复到新的隔离实例。

## 第 75 轮浏览器播放器交接

实际基线 `497baa3c90866aed9e25ff9aa2dc25d5fff1fb6e`，浏览器实测源码 `6d5399639b09cd5c3a36b75fdbe18999e172706e`。沿用 #563 的登记分支、角色、租约、契约和集成顺序。实际改动限于 `player/**`、`tests/e2e/m1/**` 和 `evidence/GZ-013/**`，无共享路径。[范围和风险](round-75-context.md) · [命令与退出码](commands.txt) · [验收和剩余项](m1-acceptance.md)。

Reviewer 对照当前 HEAD 的官方作业、Chromium 到 ATS 的 trace 与字节比较、续签后播放恢复和撤权后的停止结果。Integrator 继续依正式独立 Review 和负责人批准决定合入。退出播放器入口和隔离联验即可回滚本地运行。批准后的代码回退可撤销本轮实现和证据提交。


## ? 76 ???

???? `d3d985ceb13b6478defe80bcc3e425fccffe4cd6`????? `80164707980df0722758ead1e207b208584c2cf3`?GZ-013 / #563????? `chore/GZ-013-m1-webdav-playback`????????????????????? MOD-SOURCE?MOD-TASK??? ATS ????M1 E2E ???? Evidence????? OpenAPI V1 ??? PostgreSQL V13???????

???????????????????????? ID??????????????????? HTTP ?????????????? [????](m1-acceptance.md#?-76-??????-ats-????)???????? [????](commands.txt)????????????? Evidence ??? Git ?????

Reviewer ???? HEAD ??? CI ????????????????????????????????????? ATS ??? TCP_HIT / TCP_MISS ??????????Integrator ?????????????????????????????????????????????????????? Evidence ???????????

## 第 77 轮六帧交接和回滚证据

GZ-013 / #563，登记分支 `chore/GZ-013-m1-webdav-playback`。本轮实际基线 `66f09dc9122d766b72f804cc2aa23c9bea024110`，实施及联验 Git 提交 `ee368fb218792de4946d7b082367e1bf94a4d9b7`。沿用登记角色、独占路径和集成顺序。实际文件为 MOD-ASSET、MOD-SOURCE、MOD-TASK 交接实现与测试、WebDAV 摘要及其测试、ATS 启动脚本和说明、M1 端到端和本任务证据。公开 OpenAPI V1 和本地 V13 按既定版本使用。[本轮设计](round-77-context.md) · [验收表](m1-acceptance.md) · [命令与退出码](commands.txt) · [原始回滚日志](test-results/wsl-r77-rollback.txt)。

Reviewer 在候选 PR 的实际 HEAD 核对 Java 输入引用字段与跨主体拒绝，复核命令及前后表快照，确认旧版本三次 206 与误同步版本的摘要关系，并检查 Governance Gate、Language CI 各作业。Integrator 按正式独审和负责人批准决定集成。本轮恢复地点为一次性本地库和来源目录，停止脚本即清理。代码回退可由负责人在批准后反向提交。本地演练使用已固定 OpenList 和 M1 测试用户。同步状态和签发时间回执仍随应用进程退出。

## 第 79 轮结项交接

Status: COMPLETED — GZ-013 结项候选。

任务 GZ-013，[Issue #563](https://github.com/ElectricDogCN/Guize/issues/563)。结项分支 `chore/GZ-013-completion` 从实际 main `8116f53c944404a7cae5d4c806229dedbdf6139d` 建立。原登记为 [PR #564](https://github.com/ElectricDogCN/Guize/pull/564)。[PR #576](https://github.com/ElectricDogCN/Guize/pull/576) 合入的[独立审查](review/actual-implementation-acceptance.json)结论为 approve，无必修项。完成账本绑定 [PR #575](https://github.com/ElectricDogCN/Guize/pull/575) 的实际合并提交 `cde5dc8586fcefe120c502c65922d5d68f1a935c`。

完整交付由 [#570](https://github.com/ElectricDogCN/Guize/pull/570)、[#571](https://github.com/ElectricDogCN/Guize/pull/571)、[#572](https://github.com/ElectricDogCN/Guize/pull/572)、[#573](https://github.com/ElectricDogCN/Guize/pull/573)、[#574](https://github.com/ElectricDogCN/Guize/pull/574) 和 [#575](https://github.com/ElectricDogCN/Guize/pull/575) 构成，涵盖 OpenList/WebDAV、AssetVersion、ACL 与 ATS Range 播放、本地 PostgreSQL 持久化、浏览器播放、来源故障和缓存隔离、六帧只读交接及回滚演练。[固定验收和指标](m1-acceptance.md) · [验证命令与退出码](commands.txt) · [原始回滚日志](test-results/wsl-r77-rollback.txt)。

本次从 `review` 转为 `completed`，范围为 Task Spec、Program Plan、Active Work、完成账本及本交接。角色沿用登记，当前为 `integrator`，集成人 `ElectricDogCN`，集成顺序 1，无共享路径。使用 Task Spec v2、Program Plan v1、Active Work v1 和 Completion Ledger v1，业务契约版本见 [Task Spec](../../specs/tasks/GZ-013.md)。

三项遗留按独立审查交给后续任务。

1. 正式 IAM/OpenBao 部署联验。本次 M1 实测使用本地 ACL 提供者。
2. 播放签发暂由 `guize-asset-catalog` 承担，生产归属待 MOD-MEDIA 立项时确认。
3. 首次同步的 `inputVersionId` 暂用哨兵值，后续通过独立契约变更使该字段可空。

结项候选的提交 SHA、官方检查结果和退出状态以 PR 当前 HEAD 对应的 GitHub Actions 回执为准。集成人核对候选 HEAD、基线、独立审查和未解决线程，在负责人批准后集成并核验实际 main 的 Active Work。合入前可撤回候选。合入后如需回退，由负责人批准后提交受审的前向修正。
