# POC-006 本地实现

OpenList v4.2.6 的回环 WebDAV 与 PostgreSQL 16.15 的现有迁移可联合运行，真实只读请求取回 32 KiB 合成样本。检查点续跑和重放保留同一资产及版本，移走来源副本后资产仍存在。三类临时故障均在第二次尝试恢复，注入 403 终止并保留原状态。[固定联试和故障证据](local-trial-v1/README.md)

真实 OpenList 对授权请求返回原样本，匿名与无效测试凭据各返回 401 空体。两次 List API 分页返回同一组固定对象。正式资格还需绑定原始 HTTP、服务端读取、维护性评分和执行窗口。[认证与分页预检](native-auth-listing-readiness.json)

## 初始登记

# POC-006 核验登记

本地 OpenList/WebDAV 验证遵循 local-v1，按已终验主线登记顺序 2。登记验收后执行实验。
