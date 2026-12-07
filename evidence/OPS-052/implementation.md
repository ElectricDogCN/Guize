# OPS-052 冻结实施

从实际冻结主线 b990b3779f7025039e225cdf4b4ecbeaa0a0d1ee 激活登记。Issue #514，分支 chore/OPS-052-browser-artifact，独立审查 dsh-host-review。两条 Python 路径属于 OPS-051 授权的治理修复范围，无数据库迁移。

| 候选命中 | 放行依据 | 复验 |
| --- | --- | --- |
| 三种 Fetch credentials 模式 | Vite 6.4.2 的 modulepreload 链接与 MutationObserver 路径，crossOrigin 三分支设置同一选项对象，返回值传入 fetch；只认三个键尾 | 两份固定 JS 各命中三处 |
| React DOM 的 password 布尔标记 | React DOM 19.3.1 完整输入类型表及按 input.type 查询该表的消费者；同一键只在原始赋值规则和文本赋值规则中特判 | React 一处，Vue 零处 |
| 普通赋值、Bearer、代理 Basic、GitLab token、API token、访问密钥、私钥头 | 原规则 | 七项未签发合成值均拦截 |
| 三种无 preload 对象值、普通对象的布尔字段及其字符串近似写法 | 缺少供应包上下文 | 五项均拦截 |

只针对通过编译清单关联的 JS，并用实际读取字节的 SHA-256 绑定 OPS-051 归属证据。通用扫描结果和前端结果使用不同缓存键。归档原件仅在私有留存中读取，公开证据仅包含摘要及分类结果。

[原始回放输出](test-results/replay-scans.txt)记录了实际扫描器摘要及退出码。[复现脚本](replay-scans.py)读取原始归档并验证归档摘要。[判定来源](https://github.com/ElectricDogCN/Guize/issues/311#issuecomment-7340471164)。

候选回滚可撤回未合并 PR 并保留实际冻结事件。交接给 dsh-host-review 前核对候选头与官方 CI。结项、解冻以及实际主线复验属于后继操作。
