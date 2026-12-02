# POC-006 正常结项

Status: COMPLETED

POC-006 的固定本地执行由 PR #416 合入为 `d539b91ddd69295c56f7ee249e2aac19a9fc8662`。正常 Review 的实际主线为 `b52bcb3276542227c357a5b167978e1c82c108fe`。
固定 `local-v1` 结果包含 12 项指标和 141 份带类型原件。百度云生产互通按现行一期计划后置。
官方运行覆盖 1,124 项，保留原 1,078 项，最长 1009 秒。[实际官方 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46850404335) · [本地结果](profiles/local-v1/v1/index.yaml)

# POC-006 本地实现

OpenList v4.2.6 的回环 WebDAV 与 PostgreSQL 16.15 的现有迁移可联合运行，真实只读请求取回 32 KiB 合成样本。检查点续跑和重放保留同一资产及版本，移走来源副本后资产仍存在。三类临时故障均在第二次尝试恢复，注入 403 终止并保留原状态。[固定联试和故障证据](local-trial-v1/README.md)

真实 OpenList 对授权请求返回原样本，匿名与无效测试凭据各返回 401 空体。两次 List API 分页返回同一组固定对象。正式资格还需绑定原始 HTTP、服务端读取、维护性评分和执行窗口。[认证与分页预检](native-auth-listing-readiness.json)

新增维护性评价记录工具。它从独立审查人的书面结论生成协议记录，核对已固定的政策、文档内容和对应评价项。Windows 与 Linux 均通过本模块七项测试，覆盖原有 WebDAV 行为、文档变更拒绝、审查人不匹配及输出文件保留。测试使用合成材料，真实 OpenList 的评分仍由预先指定的审查人另行完成。[工具和输入说明](../../poc/POC-06-baidu-cloud/README.md#维护性评价) · [Windows 日志](assessment-recorder-v1/windows.txt) · [Linux 日志](assessment-recorder-v1/linux.txt) · [测试回执](assessment-recorder-v1/receipt.json)

分页采集器在独立 OpenList v4.2.6 实例完成两轮目录分页与两轮文件元数据采集，每轮各两页。目录响应通过原生解析，文件记录包含名称、字节数、修改时间、固定版本及签名存在标记。临时实例和运行目录已回收，归档仅保存本次预检的摘要和元数据。Windows 与 Linux 各九项本模块用例通过。正式执行仍须固定完整窗口、原件和运行条件。[采集方法](../../poc/POC-06-baidu-cloud/README.md#分页证据) · [回环预检](listing-collector-v1/smoke.json) · [Windows 日志](listing-collector-v1/windows.txt) · [Linux 日志](listing-collector-v1/linux.txt)

正式组装预演用现行 POC 页面派生器回读四份真实目录响应、相应子进程记录和固定样本输入，四页通过。同时再次采集四份文件元数据。预演发现维护性工具试录的四份 UTC 时间以 `+00:00` 表示，现行资格读取要求 `Z`，因此将输出统一为 `Z` 并用现行时间读取函数增加断言。[页面派生预演](listing-collector-v1/protocol-rehearsal.json)

## 固定本地实测

第二轮以实际主线 `0938e0a1f4dd918cf786e3cabd2acf66f57470e7` 运行已批准的本地合成 OpenList 和 PostgreSQL 环境。采集按鉴权、分页、文档评估、故障的顺序执行，进程退出 0。授权只读请求返回 200，两项拒绝检查返回 401。目录分页记录 4 页，评估记录 4 项，故障观察覆盖 7 类共 12 次尝试。独立回读逐份核对 138 份原件，并确认 PostgreSQL 正常停止、隔离服务已回收。[过程及结果](https://github.com/ElectricDogCN/Guize/issues/314#issuecomment-7334493025)

这批观测已通过技术回读。正式资格仍需要解决维护性有效域的事前绑定及文档原件归档。运行原件继续私有保留，后续依据受测条件是否变化判定复用。百度云生产接入按当前一期决定后置。[当前源码的完整官方 CI](https://github.com/ElectricDogCN/Guize/actions/runs/46802084089)

## 初始登记

# POC-006 核验登记

本地 OpenList/WebDAV 验证遵循 local-v1，按已终验主线登记顺序 2。登记验收后执行实验。
