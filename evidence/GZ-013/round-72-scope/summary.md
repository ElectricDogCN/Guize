# GZ-013 第 72 轮播放签发范围

M1 阶段将 `POST /api/v1/assets/{id}/playback-plans` 的最小实现临时放在已登记的 `backend/guize-asset-catalog`。接口、OpenAPI 契约和正式模块所有权保持原样。MOD-MEDIA 任务成立后只迁移实现，接口保持原样。此次临时归属是有记录的 M1 设计偏差，有效期到该迁移完成。

实施基线为 [激活 PR #569](https://github.com/ElectricDogCN/Guize/pull/569) 的主线合入提交 `b203684151ac1b8268687050c53d5e0654286a94`。工作分支为 `chore/GZ-013-m1-webdav-playback`，沿用基线的 GZ-013 登记、租约和 `outputPaths`。

## 首次同步任务引用与契约缺口

M1 的 [同步 API](../../../contracts/openapi/source/paths.yaml) 在 `202 TaskAcceptedEnvelope` 的任务引用中用 `inputVersionId: ""` 表示无输入版本。后续版本漂移的同步任务沿用上一版 ID。现行 `TaskAccepted` 允许扩展字段，`taskId`、`status`、`statusUrl` 仍是必填字段。

**契约缺口。** [任务查询](../../../contracts/openapi/task/paths.yaml) 返回 `TaskEnvelope`。[Task Schema](../../../contracts/openapi/common/schemas.yaml) 要求 `inputVersionId` 存在且匹配资源 ID 格式。首次同步没有输入版本，[V7 数据契约](../../../data/migrations/V7__create_source_sync_state.sql) 允许 `source.sync.v1` 的 `input_version_id` 为 NULL，[数据库验证用例](../../../specs/contracts/data/verify_source_sync_state.sql) 覆盖了这个场景。由契约负责人后续将 `inputVersionId` 改为可空（`nullable: true` 的业务含义，按项目 OpenAPI 3.1 Schema 表达）。本轮空串决定适用于 `202` 引用。

使用 `jsonschema.Draft202012Validator` 对现有 Schema 验证。样例的任务 ID、`statusUrl` 和其他必填字段统一取合法值，仅替换 `inputVersionId`。

| `inputVersionId` | `TaskAccepted` | `Task` |
| --- | --- | --- |
| `""` | 通过 | 失败，空串不匹配 `^[a-z]{2,12}_[A-Za-z0-9_-]{1,64}$` |
| `null` | 通过 | 失败，要求字符串 |
| `"ver_previous"` | 通过 | 通过 |

首次同步仍无法在 `statusUrl` 返回契约合法且真实的任务详情。需要明确允许轮询响应在 M1 临时使用空串，或先发布可空契约。

## 已执行验证

在 WSL Ubuntu 的仓库根目录运行 `python3 -B -m unittest discover -s plugins/connectors/webdav/tests -v`。原有 6 项通过，退出码 0。WSL 可调用现有 Temurin JDK 17。Java 实现、端到端及本轮官方 CI 待首次同步的轮询口径确定后执行。
