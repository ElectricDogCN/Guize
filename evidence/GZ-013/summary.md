# GZ-013 预约摘要

WP-M1 / W12，high。本候选登记 Task、Program 状态和 Active Work，基于 `8063aae76e6d1382aaf496b2c20f6d2207a03ed9`。验收依据为预约 PR 当前 HEAD 的完整 Governance Gate。业务联验在登记合入并激活后开始。[交接](handoff.md)。

## 第 72 轮实施记录

状态为 `NEEDS_REVIEW`。独立的 Java 17 来源管理服务完成回环 WebDAV 登记、幂等异步同步、版本列表及资产目录的 ACL 播放签发。受签发约束的 Range 通过已交付的 WebDAV 插件读取。首次任务状态使用 [临时哨兵](round-72-scope/summary.md)。

原始日志按 [验证命令](commands.txt) 归档。正式 M1 仍需真实 OpenList 和 ATS 缓存链路、播放器 seek、PostgreSQL 持久化和 IAM/OpenBao、原子审计、范围及源故障下的发布验收。[本地固定验收](m1-acceptance.md) · [独立审查交接](handoff.md)

## 第 73 轮

真实 OpenList v4.2.6、ATS 9.2.3 与本地 Java M1 应用在 WSL 完成 Range 联验。三个合法读取均为精确 206，越界 416，失配 If-Range 412，跨主体、匿名、过期和撤权后均 403。OpenList 原生访问日志证明拒绝场景的 GET 增量为零。[验收](m1-acceptance.md) · [启动器](../../edge/ats/README.md) · [原始输出](test-results/wsl-ats-e2e.txt)。GZ-013 仍为 `in_progress`。
