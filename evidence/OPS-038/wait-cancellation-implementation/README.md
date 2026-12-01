# OPS-038 无租约等待任务的取消验证

固定受测实现 a28ca623619909fd7cf39389c6b9872e6f8baa2f，实际目标基线 9816953253c86eed657f3817d774871c006ce6fd。上一固定头 5b1de33d6926c9859f4c0e6d127e653d5cbe4c7f 的 1,120 项测试全部通过。审查发现当前取消入口要求已释放的活动登记，冻结时也无法通过重新登记绕过此缺口。保留首轮结论和审查记录。[首轮官方 CI #1288](https://github.com/ElectricDogCN/Guize/actions/runs/46557227478) · [审查发现](https://github.com/ElectricDogCN/Guize/pull/387#discussion_r4748207377)

普通任务以真实目标 Git 基线上的检查点、原租约来源和 Task Spec 身份确认无租约等待。取消时记录既有结构化取消证据，保留同伴登记、外部阻断项、结项台账和原检查点。普通和冻结两种 Program 状态已验证。原带租约取消和冻结约束继续执行。

专用 Linux 容器在该固定提交通过 13 项原生门禁和 8 项定向测试。定向覆盖普通和冻结状态下的无租约取消、继承的原取消、缺失或伪造检查点、其他登记或台账修改，以及证据和检查点保护。Windows 定向 16 项通过。无任务参数的转换、生命周期和历史原生入口也以普通及冻结夹具验证通过。独立技术回执 SHA-256 为 930fa3a7d6afe4d05f93f975dfa8569f96952452f27e79eda865904713803fba。[原生验收回执](native-receipt.json) · [原始输出清单](native/SHA256SUMS) · [定向结果](native/cancellation.xml)

以下命令在专用容器的仓库根目录运行。日志中的命令字段按显示顺序拼接参数。

```bash
python3 -m pytest -q --junitxml=/results/cancellation.xml tests/governance/test_program_plan_transitions.py tests/governance/test_remaining_lifecycle_guards.py tests/governance/test_forward_recovery.py -k 'parked_task or test_valid_cancellation_passes or test_cancellation_rejects or test_frozen_block_or_cancel'
```

Linux 日志和 JUnit 按原字节收录。Windows 生成的回执统一使用 LF 换行，原回执 SHA-256 为 df73b98415b99742c15f421da32f77a7fd6339578e11e04016d43decb62d6e83。

本地收集 1,123 项，现行 1,110 项按原顺序保留。旧头官方覆盖和固定验证输入可追溯。完整官方 CI 在最终 PR 头运行。[收集对照](collection.json) · [本归档校验清单](SHA256SUMS)
