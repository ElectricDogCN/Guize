# GZ-013 第 72 轮播放签发范围

M1 阶段将 `POST /api/v1/assets/{id}/playback-plans` 的最小实现临时放在已登记的 `backend/guize-asset-catalog`。接口、OpenAPI 契约和正式模块所有权保持原样。MOD-MEDIA 任务成立后只迁移实现，接口保持原样。此次临时归属是有记录的 M1 设计偏差，有效期到该迁移完成。

实施基线为 [激活 PR #569](https://github.com/ElectricDogCN/Guize/pull/569) 的主线合入提交 `b203684151ac1b8268687050c53d5e0654286a94`。工作分支为 `chore/GZ-013-m1-webdav-playback`，沿用基线的 GZ-013 登记、租约和 `outputPaths`。

## 实施阻断

[同步 API](../../../contracts/openapi/source/paths.yaml) 返回 `202 TaskAcceptedEnvelope`，状态地址绑定 `GET /api/v1/tasks/{taskId}`。[任务查询](../../../contracts/openapi/task/paths.yaml) 的成功响应使用 `TaskEnvelope`。[Task Schema](../../../contracts/openapi/common/schemas.yaml) 强制 `inputVersionId` 为字符串。[V7 数据契约](../../../data/migrations/V7__create_source_sync_state.sql) 允许 `source.sync.v1` 的 `input_version_id` 为 NULL，[数据库验证用例](../../../specs/contracts/data/verify_source_sync_state.sql) 正是这样创建同步任务。首次同步进入 QUEUED 时还没有输入 AssetVersion。

用 Python `jsonschema.Draft202012Validator` 直接校验现有 Task Schema。对合法 ID 和状态的 `source.sync.v1` 任务，省略 `inputVersionId` 得到 `'inputVersionId' is a required property`，提供 null 得到 `None is not of type 'string'`。需要先确定同步任务无输入版本时的状态响应契约，才能实施可轮询的首次同步。

## 已执行验证

在 WSL Ubuntu 的仓库根目录运行 `python3 -B -m unittest discover -s plugins/connectors/webdav/tests -v`。原有 6 项通过，退出码 0。WSL 可调用现有 Temurin JDK 17。Java 实现、端到端及本轮官方 CI 待解除阻断后执行。
