# GZ-034 Worker 实施审查交接

## 当前结项

阶段 `completed/integrator`，工作分支 `chore/GZ-034-worker-wheel`，基线 `3ba8cf94a6ed35c976e2770889c0b9c413f2247a`。Issue [#392](https://github.com/ElectricDogCN/Guize/issues/392) 已按 completed 关闭。已受验正常 Review 为 `3266eaf72b03f8367a5cd5a509b6f65a26c026c0`，原实施 [#469](https://github.com/ElectricDogCN/Guize/pull/469) 合入 `debaa1ac84a7304b300f147153308cbee7351d36`。 [结项回执](completion/review-acceptance.json) 固定官方和原生复验。

Status: COMPLETED

Owner ElectricDogCN，Coordinator、Implementer 和 Integrator 为 /root，Reviewer 为 `/root/gz022_planning_independent_review`。Reviewer 核对精确结项源，Integrator 合入后完整复验，仅释放 GZ-034 登记。核实实际结项后按精确头清理结束分支。插件和跨模块真实联验继续使用现有证据与各任务范围。

### 本次结项实际文件

- `evidence/GZ-034/commands.txt`
- `evidence/GZ-034/completion/review-acceptance.json`
- `evidence/GZ-034/handoff.md`
- `evidence/GZ-034/summary.md`
- `evidence/GZ-034/test-results/README.md`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/coordination/task-completions.yaml`
- `specs/tasks/GZ-034.md`

## 历史交接

以下保留审查及此前阶段的交接原文。

Task GZ-034，Issue [#392](https://github.com/ElectricDogCN/Guize/issues/392)，阶段 `review/reviewer`，准确基线 `debaa1ac84a7304b300f147153308cbee7351d36`，工作分支 `chore/GZ-034-worker-wheel`。Owner ElectricDogCN，Coordinator、Implementer、Integrator 为 /root，Reviewer 为 `/root/gz022_planning_independent_review`。W5 顺序 1，共享范围为空。

产品实施 [#469](https://github.com/ElectricDogCN/Guize/pull/469) 实际合入 `debaa1ac84a7304b300f147153308cbee7351d36`，实际官方 [#1431](https://github.com/ElectricDogCN/Guize/actions/runs/47264059496)。[正式实施验收](review/implementation-acceptance.json) 可恢复实际独立决定、完整 1,140 项库存、实际原生命令、退出与 11 份输出。[双平台回执](test-results/isolated-worker-wheel-inputs.json) 保留同一 Worker Wheel、40 条固定协议向量、无效 SDK 及受测源码。

- `evidence/GZ-034/changed-files.md`
- `evidence/GZ-034/commands.txt`
- `evidence/GZ-034/handoff.md`
- `evidence/GZ-034/review/implementation-acceptance.json`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/tasks/GZ-034.md`

Reviewer 核对本头及当前 PR 的完整原生与官方源，Integrator 按准确头合入并验证实际主线。实际验证通过后办理 Issue 关闭与单独正式 Completion。若候选或实际验证失败，保留源码和原件，按当前阶段修订。

## 历史实施交接

# GZ-034 Worker 打包实施交接

Task GZ-034，Issue [#392](https://github.com/ElectricDogCN/Guize/issues/392)，阶段 `in_progress/implementer`。准确基线 `a7dbdf65e1b8ab767baa563379a5b3240a0130d1`，受验登记 `0f0af745d9f0e8bcd36d35fd957081d4d484e1c1`，工作分支 `chore/GZ-034-worker-wheel`。Owner ElectricDogCN，Coordinator、Implementer、Integrator 为 `/root`，Reviewer 为 `/root/gz022_planning_independent_review`。W5 序号 1，租约至 `2026-12-09T19:44:40Z`。共享范围为空。

启用提交 `8ee610093ee90cc89864b79e327232f9cc0e4622`。本轮安装既有 `worker-v1` 启动入口并加入不继承宿主 Python 包的离线安装回归。核心运行时、工作流契约、播放和设备适配由原任务承接。[文件清单](changed-files.md)、[执行命令](commands.txt) 和 [双平台原始回执](test-results/isolated-worker-wheel-inputs.json) 均可恢复。固定同 Wheel 和 SDK、分发依赖版本、安装证明及准确源码摘要均由同一记录绑定。本轮官方源和原生命令按正式 PR 的准确头公布。

私有预演源 `22c9e868bdc5ae7d366f17d676fd8fb126ca2cf4` 的 [13 条实际命令、退出码、双父预览和原文](test-results/private-worker-rehearsal-22c9e868.json) 可逐字恢复，SHA-256 `378b65a02a0a5a9821c2db68f428a955af245cfb4886a54159a12415634f987a`。正式修订按当前 PR 的准确提交与同头原始结果交接。

Reviewer 核对两平台一次性受测范围、版本适用性、准确头和完整官方源。Integrator 普通合入并以真实主线复验。候选撤回时保留准确头和受验原件。已合入需调整时通过正式任务修订，待新产物和实际主线复验后办理。

## 登记交接

# GZ-034 独立 Worker 登记交接

Task GZ-034，Issue [#392](https://github.com/ElectricDogCN/Guize/issues/392)，PR [#465](https://github.com/ElectricDogCN/Guize/pull/465)，阶段 `reserved/coordinator`，准确登记基线 `a509cb5f19417d25ba80dd335b0ee90b75687f53`，工作分支 `chore/GZ-034-worker-wheel`。Owner ElectricDogCN，Coordinator、Implementer、Integrator 为 `/root`，Reviewer 为 `/root/gz022_planning_independent_review`，W5 集成序号 1，租约至 `2026-12-09T19:44:40Z`。独占范围是 Worker 的 Python 打包配置、安装回归和自身 Evidence。共享写范围为空。输入契约是 `WORKER-CONTRACT-V1` 和 `WORKFLOW-CONTRACT-V1`，提供任务为已结项的 GZ-008 与 GZ-031。

原受测头 `dc6b73b16f26657b8ef7088737c53f2a5a6a35a2` 的 13 项命令、退出码、完整原文和逐项 SHA-256 可从[准确原生回执](test-results/reservation-source-dc6b73b1.json)恢复，完整官方源见 [#1423](https://github.com/ElectricDogCN/Guize/actions/runs/47189195223)。本次交接修订遵循[原审查意见](https://github.com/ElectricDogCN/Guize/pull/465#discussion_r4790546287)。修订的 [正式 PR](https://github.com/ElectricDogCN/Guize/pull/465) 按准确头记录本轮 13 项再验收和独立审查。[真实文件清单](changed-files.md) 列明全部净变更。[历史同 Wheel 可行性](pre-registration-feasibility.json) 保存原始样本。

Reviewer 拿到修订头后，先核对 PR 的准确 SHA、已修复的交接路径和可恢复原件，再检查完整官方源的 1,140 项，并核对原 1,078 个身份及 30 分钟作业上限。Integrator 等同头独立批准再执行 expected-head 普通合入，随后在实际合并 SHA 上核对 Registry、Program、原生及全量官方 CI。

撤回未合入的候选时，在 #465 保存当前 SHA 和失败回执，关闭 PR 并保留 Issue #392，核对引用后仅清理确定结束的工作分支。合入后若实际登记复验失败，保留实际 SHA 和全部回执，在 #392 建立正规取消或登记修订，按当前 Registry、Program 和任务状态提交准确元数据变更并复验。原始 PR 和提交可作为回退证据。
