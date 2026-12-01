# OPS-040 实施与固定归档验收

实施 PR #405 的合入 `1126b5a96fb4176692577dc1b4e2f97af4ffb3ae` 具有受审树 `10cc80e79d1400976bc82869c31bc45882d69f0e` 及有序父提交 `815548cb41e2ec8a73aef694d8a20955bfad5471` 和 `d9f6b01bb3a724a12a998879a6c29f0be559d389`。完整官方源与实际主线各通过五个作业和 1,124 项测试，逐项保留原 1,078 项。源最长作业 1020 秒，实际主线最长 635 秒。实际主线 13 项原生检查全部通过，保留 27 份原件及脚本中断的恢复记录。[实施 PR](https://github.com/ElectricDogCN/Guize/pull/405) · [源 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46697582419) · [实际主线 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46701617290)

专用服务器从固定提交建立自包含 Git 对象库，通过连通性核验后在隔离容器中装载原始归档。首轮装载故障发生在两项归档检查之前。数据盘执行保留了两项超时原件，内存方案在复制阶段退出。现行资格复验改用本机 WSL 的隔离网络命名空间和 ext4 工作区。两项检查均从同一提交和四份固定归档输入重建检出，复验 304 条路径和 137 个 LFS 对象。原 ATS、热缓存撤权和百万文件实测继续引用原验收入口。

本机单独运行各项时超过原执行器时限。随后以现有命令同时选择 POC-03 和 POC-05，让两项复用共同的只读 Git 历史检查。表中两项对应同一次完整执行，共用原始日志、退出码和壁钟读数。外层 `date +%s` 的差值为 2960 秒，和执行器配置的 2700 秒有偏差。原入口已记录退出 0，未采集单调时钟用时。

| 项目 | 实测归档 | 当前资格退出码 | 执行器读数（秒） | 原日志 SHA-256 |
| --- | --- | --- | --- | --- |
| POC-003 | `attempt-010` | 0 | 2960 | `e2d249691cff81b6a0928302b2d865b59ce474468d1a174d8fba2bb6c13724f7` |
| POC-005 | `attempt-023` | 0 | 2960 | `e2d249691cff81b6a0928302b2d865b59ce474468d1a174d8fba2bb6c13724f7` |

两项现行归档资格都通过独立审查。原试验输入、历史来源、批准、样本和阈值按归档引用。复验记录及官方、原生和独立回执摘要见 [资格记录](recorded-qualification.json)。

审查可直接打开 [完整命令输出](qualification-records/qualification.txt)、[原执行回执](qualification-records/command-receipt.json)、[退出原件](qualification-records/program-exit.txt)、[Git 身份](qualification-records/actual-identity.txt)、[运行环境与输入](qualification-records/runtime-and-inputs.txt)、[装载回执](qualification-records/preparation.json) 与 [独立资格回执](qualification-records/independent-qualification-review.json)。[POC-003](qualification-records/POC-03.result.json) 和 [POC-005](qualification-records/POC-05.result.json) 的回执都指向该次完整执行。

公开副本把 Python 的本机绝对路径写成 `python3`，公开 JSON 同时标明日志原件摘要及当前可打开副本的路径和摘要。命令参数、检查输出、退出、证明范围和独立审查结论来自原件。记录清单逐项提供原件和可取回副本的 SHA-256，命令回执、装载回执、运行信息、退出及 Git 身份按原字节留存。
