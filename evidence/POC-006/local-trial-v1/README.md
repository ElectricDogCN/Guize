# POC-006 固定本地试验记录

范围为 `GENERIC_OPENLIST_SANDBOX`，资源为原版 OpenList v4.2.6、回环 WebDAV 和独立 PostgreSQL 16.15。软件版本和样本已经独立审查。正式证据资格按计划继续验收。

- 正常联试使用固定源码 `2dc220b8`，从 UTC 10:26:42 至 10:26:44。恢复检查点、重放去重和来源不可用后的资产保留全部通过。试验来源副本已恢复。[正常联试](functional/README.md)
- 四组故障在固定源码 `de2bf104` 上执行，从 UTC 10:34:50 至 10:34:56。分组使用四个独立迁移模板克隆。回环试验端分别注入 429、503、断连或测试授权到期。三个瞬态情况各用两次请求并恢复一次真实 OpenList 读取。429 的实际重试间隔为 1.000093 秒。注入的 403 在第一次请求后终止，真实来源文件读取数为零，数据库前后状态相同。[四组结果](faults/verified-result.json)

固定合成样本使用 seed `guize:poc006:local-fixture:v1:<文件名>`，追加从零开始的四字节大端块序号，对每块计算 SHA-256 再按顺序连接。两个文件分别为 listing-a.bin 32,768 字节和 listing-b.bin 16,384 字节，后者用于完整列表对照。用本目录的 [原始样本清单](fixture-manifest.json) 复现实验。将清单逐字节复制到隔离的试验目录，在同目录下的 `fixture-source/` 生成两个样本。两个执行入口都要求清单的 SHA-256 `788d63d4e97b77dcbebcd2e1ecf96af6d0ffc80430ac011064e61799cad3b83b`。根目录运行 `python -m unittest discover -s poc/POC-06-baidu-cloud -p test_openlist_webdav.py` 可离线验证再生样本及两个清单入口。[样本审批](approvals/poc006-local-v1-sample-independent-approval.json) · [已记录原件](SHA256SUMS)
