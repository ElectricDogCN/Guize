# POC-008 恢复登记

Issue [#298](https://github.com/ElectricDogCN/Guize/issues/298)。参照 [PR #507](https://github.com/ElectricDogCN/Guize/pull/507)，将 POC-008 从 blocked 恢复为 reserved。实际主线基线为 `b84d52ac084004dcd0f33fcefdfe4e47f564654b`，分支为 `chore/POC-008-reregister`，租约为 2026-12-08T07:48:23Z 至 2026-12-15T07:48:23Z（168 小时）。GZ-010 已完成，继续使用 POC-PROTOCOL-V1。角色、模块、路径租约和集成顺序以 Task Spec 和登记为准。

[原等待检查点](wait-checkpoints/e836f8b492dd5a9432c237f689493e6f2b3561c7.json)记录了恢复条件。OPS-051 完成 [#311](https://github.com/ElectricDogCN/Guize/issues/311) 的授权与准入，OPS-052 在 [#514](https://github.com/ElectricDogCN/Guize/issues/514) 执行修复并复验固定原件。扫描器修复已合入 [4465743f](https://github.com/ElectricDogCN/Guize/commit/4465743f039df9cf7ba086af3215973c06e5486c)，实际主线 [CI #1527](https://github.com/ElectricDogCN/Guize/actions/runs/47944529533) 成功。复验和独立接受原件见 [evidence/OPS-052](../OPS-052/)。

## 固定输入核对

从私有留存的 `profiles/local-v1/v1/builds/` 直接读取两份构建原件，以 PowerShell `(Get-Item -LiteralPath $file).Length` 和 `(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash` 计算字节数及摘要。留存的 `execution.json` 绑定实验源码 `a49cd2954794eb55a2e43c2f81a2cca4f7aa7dca`。两份原件均与 [OPS-052 回放输出](../OPS-052/test-results/replay-scans.txt)一致。

| 构建原件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `react/assets/index-hAmeCPkz.js` | 236,090 | `9596d014706b44d6ca418e6039e1369b920cb7e20b7091e6e67adba6e7231863` |
| `vue/assets/index-BCtkA2V-.js` | 78,703 | `906497c1d692c9caae34a8ccb94051661ed480bfdc476535051666a34d88f391` |

用 `git rev-parse <commit>:<path>` 比较固定源码与登记基线。前端实验子树均为 `ad8e5ebc3b38003c1f088db7b556b08250452aea`，实验计划对象均为 `05849dc7ec1d9064d5e0cfe2092dca74a2b79334`。

## 验证与交接

以 `python scripts/check-task-file.py --task POC-008`、`python scripts/check-evidence.py --task POC-008`、差异范围和候选 PR 官方 CI 验证本次登记。独立审核人复核固定输入、依赖、租约和同一候选头的 CI，集成人按项目规则交接。登记候选可在合入前撤回，合入后通过任务流程释放本次租约。
