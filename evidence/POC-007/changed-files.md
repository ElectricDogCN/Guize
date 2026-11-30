# POC-007 当前实施变更

本候选相对当前同步基线的路径如下。正式提交随实际受验基线复核。

- `evidence/POC-007/.gitattributes`
- `evidence/POC-007/changed-files.md`
- `evidence/POC-007/commands.txt`
- `evidence/POC-007/handoff.md`
- `evidence/POC-007/summary.md`
- `evidence/POC-007/test-results/README.md`
- `evidence/POC-007/test-results/native-fixture-replay-preflight.json`
- `evidence/POC-007/test-results/openlist-direct-origin-response-preflight.json`
- `evidence/POC-007/test-results/openlist-tls-bounded-rate-preflight.json`
- `evidence/POC-007/test-results/openlist-tls-bounded-read-observation-preflight.json`
- `evidence/POC-007/test-results/openlist-tls-bounded-streaming-preflight.json`
- `evidence/POC-007/test-results/openlist-tls-range-preflight.json`
- `evidence/POC-007/test-results/openlist-tls-raw-response-preflight.json`
- `poc/POC-07-public-network/README.md`
- `poc/POC-07-public-network/access_evidence.py`
- `poc/POC-07-public-network/assemble_access_execution.py`
- `poc/POC-07-public-network/capture_playback.py`
- `poc/POC-07-public-network/native_access_capture.py`
- `poc/POC-07-public-network/observe_fixture.py`
- `poc/POC-07-public-network/playback_gateway.py`
- `poc/POC-07-public-network/replay_fixture.py`
- `poc/POC-07-public-network/resource_gateway.py`
- `poc/POC-07-public-network/run_local_access_replay.py`
- `poc/POC-07-public-network/run_local_replay.py`
- `poc/POC-07-public-network/run_local_resource_replay.py`
- `poc/POC-07-public-network/stream_fixture.py`
- `poc/POC-07-public-network/test_playback_grants.py`
- `poc/POC-07-public-network/test_stream_fixture.py`
- `poc/POC-07-public-network/verify_fixture.py`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/tasks/POC-007.md`

## 历史记录

# 登记变更

- `specs/coordination/program-plan.yaml` 更新自身任务及 POC 镜像状态。
- `specs/coordination/active-work.yaml` 加入本任务的活动路径、依赖和租约。
- `specs/tasks/POC-007.md` 声明本任务范围。
- `evidence/POC-007/**` 记录登记与交接。

## 实施启动

- `specs/coordination/program-plan.yaml`、`specs/coordination/active-work.yaml` 和 `specs/tasks/POC-007.md` 更新本任务的实施状态及已验基线。
- `poc/POC-07-public-network/` 保存本地实验的样本校验入口。
- `evidence/POC-007/` 保存实施交接和预检结果。

- `evidence/POC-007/test-results/current-implementation-controls.json` 保存固定实施预检的公开文字回执。
