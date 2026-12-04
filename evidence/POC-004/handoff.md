# POC-004 正常激活交接

Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)。准确基线 `a14a04acb7beb49cd3777e6a8c5cfb791daebabb`，工作分支 `chore/POC-004-local-openlist-validation`，阶段 `in_progress/implementer`。独立审核人为 /root/gz022_planning_independent_review，使用原登记的共享、独占范围与租约。

受验 [登记 PR #490](https://github.com/ElectricDogCN/Guize/pull/490) 和 [实际源 CI](https://github.com/ElectricDogCN/Guize/actions/runs/47381881063) 的独立结论、库存和 11 项原始输出见 [登记原件](activation/actual-reservation-acceptance.json)。本轮八条路径列于[清单](changed-files.md)， [命令](commands.txt)和[验证索引](test-results/README.md)记录当前入口。

## 下一阶段

先复核准确源与实际主线的完整 CI 和独立审查，再准备样本、资源、观察器的前瞻批准。本轮只推进任务角色。联合测量须在其固定窗口内执行，并绑定同一合成输入、OpenList 构建、容量配置和数据库初态。

## 撤回与返修

合入前保留准确候选和原命令，按实际审查修订。合入后若需返修，在当前主线上恢复准确登记状态，保留原实验与审批记录并重新核验准确主线。

## 历史交接

# POC-004 本地 OpenList 验收交接

Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)。本轮为 `reserved/coordinator`，基线 `c423119488b68d6e4c017a3c05262c519cc0f357`，登记分支 `chore/POC-004-local-openlist-validation-reservation`，工作分支 `chore/POC-004-local-openlist-validation`。独立审核人为 /root/gz022_planning_independent_review，租约以 Task Spec 和 Registry 为准。

工作依赖已完成的 GZ-010。现有 POC-004 计划只读使用，采用 `RES-OPENLIST-LOCAL`、`SAMPLE-STORAGE-FIXTURE` 和 `local-v1`。先在正式批准中绑定一份合成样本、OpenList 固定构建、数据库初态、限额和采集器。接续在同一隔离窗口采集 17 项观测，保留命令、原输出、容量和进程记录。已有分量回执用于准备采集器。范围和实际文件见 [清单](changed-files.md)。

## 下一阶段

Reviewer 核对准确源、登记、完整 CI 和原证据边界。Integrator 按准确头普通合入并复验实际主线。实际登记受验后，Implementer 准备前瞻批准样本和独立执行配置，经对应审查后才采集联合窗口。

## 撤回与返修

合入前按审核结果修订或撤回当前候选。合入后按正常生命周期取消自身登记或在新基线上修订，保留原批准、失败和测量记录，恢复后复验准确源和实际主线。
