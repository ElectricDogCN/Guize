# POC-004 本地 OpenList 验收交接

Issue [#444](https://github.com/ElectricDogCN/Guize/issues/444)。本轮为 `reserved/coordinator`，基线 `c423119488b68d6e4c017a3c05262c519cc0f357`，登记分支 `chore/POC-004-local-openlist-validation-reservation`，工作分支 `chore/POC-004-local-openlist-validation`。独立审核人为 /root/gz022_planning_independent_review，租约以 Task Spec 和 Registry 为准。

工作依赖已完成的 GZ-010。现有 POC-004 计划只读使用，采用 `RES-OPENLIST-LOCAL`、`SAMPLE-STORAGE-FIXTURE` 和 `local-v1`。先在正式批准中绑定一份合成样本、OpenList 固定构建、数据库初态、限额和采集器。接续在同一隔离窗口采集 17 项观测，保留命令、原输出、容量和进程记录。已有分量回执用于准备采集器。范围和实际文件见 [清单](changed-files.md)。

## 下一阶段

Reviewer 核对准确源、登记、完整 CI 和原证据边界。Integrator 按准确头普通合入并复验实际主线。实际登记受验后，Implementer 准备前瞻批准样本和独立执行配置，经对应审查后才采集联合窗口。

## 撤回与返修

合入前按审核结果修订或撤回当前候选。合入后按正常生命周期取消自身登记或在新基线上修订，保留原批准、失败和测量记录，恢复后复验准确源和实际主线。
