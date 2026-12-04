# OPS-049 登记交接

Task OPS-049，Issue [#498](https://github.com/ElectricDogCN/Guize/issues/498)，分支 `chore/OPS-049-poc004-archive-admission`，实际基线 `7b0d2e2d525371c27d63a1259ccb89dd06309cf1`。阶段为 `reserved/coordinator`，Foundation 集成序号 40，共享写入路径为空。Owner 为 ElectricDogCN，Coordinator、Implementer 和 Integrator 为 /root，Reviewer 为 /root/gz022_planning_independent_review。租约见 [Task Spec](../../specs/tasks/OPS-049.md) 与 [登记](../../specs/coordination/active-work.yaml)。

登记对象和授权意向初始固定在 `111c3985e6d9fb97c1bdbef3ce75c7c8e72a2a72`，树 `e463b816b9d89d571909fc1a8ba51bf3db88c53f`。这一提交之后只加交接和检查原件，活动登记、Task Spec 和授权原件保持原字节。确切候选头由 PR 和官方 CI 绑定。全部实际路径见 [文件清单](changed-files.md)。本阶段使用版本 1 的 [归档准入意向](clock-archive-admission-intent.json)，继续消费 CONTRACT-PROGRAM-PLAN、CONTRACT-TASK-SPEC 和 CONTRACT-ACTIVE-WORK。

[复跑命令](commands.txt)与[固定登记源的 13 项原生输出和双父冒烟](test-results/reservation-source-111c3985.json)可供接手人复验，退出码均为 0。该回执仅绑定上面的登记原始头。首版草稿因 Task Spec 缺依赖章节被拒绝，随后补齐；当前资料补录之后的候选头仍需独立验收和完整官方源 CI。POC-004 原始现场仍在固定 `97535236`，资格校验器需后继正式授权，凭据扫描和现行 17 项测量保持。

Reviewer 核对本阶段范围、准确头、每项命令和第一轮完整官方源 CI。Integrator 仅普通合并同头并复验实际主线。实际登记独立受验后，Coordinator 核对 #498 开放及当前租约，办理独立的 `reserved/coordinator` 到 `in_progress/implementer` 启用。后继 OPS-050 在本任务正常完成并释放后另行登记。

合入前保留准确候选及原始输出，按审查意见在该范围返修或撤回候选，回读实际主线。若合入后的验证失败，保留实际失败及回执，在新的实际主线上按正常生命周期修复并完整复验。后继路径、原实验和其他任务不随登记撤回而改写。
