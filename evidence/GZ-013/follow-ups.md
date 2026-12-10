# GZ-013 首批实施建议

先提交 `evidence/GZ-013/m1-acceptance.md` 和 `tests/e2e/m1/test_webdav_playback.py`，固定验收输入与场景。随后从现有 `SourceManagementModule.java` 和 `AssetCatalogModule.java` 的模块入口实现来源到版本的事务边界并增加同模块测试，复用已交付的 WebDAV 插件。再从 `IdentityAccessModule.java` 接入授权与撤销，在 `edge/` 下落地 ATS 配置和授权检查，在 `player/src/player.js` 验证 seek。任务状态及审计由各自模块入口承接。

从仓库根运行 Java 和插件基础验证，前端使用其固定构建命令。完整联验须有隔离的 OpenList、PostgreSQL 与 ATS 测试实例，记录固定版本及样本，按现有 API 映射驱动端到端脚本。

```bash
mvn --batch-mode --no-transfer-progress -f backend/pom.xml test
(cd plugins/connectors/webdav && python3 -m unittest discover -s tests)
(cd player && npm ci && npm test && npm run build)
```
