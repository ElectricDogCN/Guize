# POC-006 本地实现

OpenList v4.2.6 的回环 WebDAV 与 PostgreSQL 16.15 的现有迁移可联合运行，真实只读请求取回 32 KiB 合成样本。检查点续跑和重放保留同一资产及版本，移走来源副本后资产仍存在。三类临时故障均在第二次尝试恢复，注入 403 终止并保留原状态。[固定联试和故障证据](local-trial-v1/README.md)

真实 OpenList 对授权请求返回原样本，匿名与无效测试凭据各返回 401 空体。两次 List API 分页返回同一组固定对象。正式资格还需绑定原始 HTTP、服务端读取、维护性评分和执行窗口。[认证与分页预检](native-auth-listing-readiness.json)

新增维护性评价记录工具。它从独立审查人的书面结论生成协议记录，核对已固定的政策、文档内容和对应评价项。Windows 与 Linux 均通过本模块七项测试，覆盖原有 WebDAV 行为、文档变更拒绝、审查人不匹配及输出文件保留。测试使用合成材料，真实 OpenList 的评分仍由预先指定的审查人另行完成。[工具和输入说明](../../poc/POC-06-baidu-cloud/README.md#维护性评价) · [Windows 日志](assessment-recorder-v1/windows.txt) · [Linux 日志](assessment-recorder-v1/linux.txt) · [测试回执](assessment-recorder-v1/receipt.json)

分页采集器在独立 OpenList v4.2.6 实例完成两轮目录分页与两轮文件元数据采集，每轮各两页。目录响应通过原生解析，文件记录包含名称、字节数、修改时间、固定版本及签名存在标记。临时实例和运行目录已回收，归档仅保存本次预检的摘要和元数据。Windows 与 Linux 各九项本模块用例通过。正式执行仍须固定完整窗口、原件和运行条件。[采集方法](../../poc/POC-06-baidu-cloud/README.md#分页证据) · [回环预检](listing-collector-v1/smoke.json) · [Windows 日志](listing-collector-v1/windows.txt) · [Linux 日志](listing-collector-v1/linux.txt)

正式组装预演用现行 POC 页面派生器回读四份真实目录响应、相应子进程记录和固定样本输入，四页通过。同时再次采集四份文件元数据。预演发现维护性工具试录的四份 UTC 时间以 `+00:00` 表示，现行资格读取要求 `Z`，因此将输出统一为 `Z` 并用现行时间读取函数增加断言。[页面派生预演](listing-collector-v1/protocol-rehearsal.json)

## 初始登记

# POC-006 核验登记

本地 OpenList/WebDAV 验证遵循 local-v1，按已终验主线登记顺序 2。登记验收后执行实验。
