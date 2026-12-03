# OPS-045 Worker 独立规划登记交接

Task OPS-045，Issue [#462](https://github.com/ElectricDogCN/Guize/issues/462)，阶段 `reserved/coordinator`。基线 `3a7d7e64374d1fa36b3e83cea661a1990e946c89`，工作分支 `chore/OPS-045-v1-worker-planning`，Foundation 集成序号 36，租约至 `2026-12-09T18:19:45Z`。Owner ElectricDogCN，Coordinator、Implementer、Integrator 为 `/root`，Reviewer 为 `/root/gz022_planning_independent_review`。

本次固定父、当前任务元数据和本任务 Evidence。共享写范围为空，Program 是本任务唯一业务独占路径。原始声明绑定 GZ-012，Worker 交付仍由独立 Issue [#392](https://github.com/ElectricDogCN/Guize/issues/392) 承接。Worker 消费 `WORKER-CONTRACT-V1` 和 `WORKFLOW-CONTRACT-V1`。私有预演 `cc66e4dfeb86d34c976d14a022262bfa83cd3b43` 的 13 项实际命令、退出码与原生输出见[登记预演原件](test-results/native-registration-rehearsal.json)。本次已补交接回执，准确可发布头重新运行全组，确切回执随该头的正式 PR 公布。[Worker 早期样本](pre-registration-readiness.json) 记录固定 Wheel 的私有可行性，产品验收由 GZ-034 承接。

Reviewer 核对准确提交、实际文件、固定源及全量官方 CI。Integrator 以准确头普通合入，并复验实际主线 CI 与登记有效性，通过后单独启用同一声明。登记候选失败时保留真实日志，沿正常流程修订或关闭。已合入的登记按任务生命周期取消或完成。

[原始声明](v1-implementation-split.json) · [命令](commands.txt) · [测试回执](test-results/README.md)
