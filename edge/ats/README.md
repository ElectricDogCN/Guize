# GZ-013 本地 OpenList + ATS 联验

在 Ubuntu amd64 或 WSL Ubuntu 以普通用户从仓库根目录执行。需要 ATS 9.2、JDK 17 或 21、Maven 3.9、Python 3.11+、curl。安装 Ubuntu 的 `trafficserver` 软件包即可，启动器使用自己的临时 ATS 配置和端口。

```bash
sudo apt-get install -y trafficserver
python3 -m venv /tmp/guize-m1-venv
/tmp/guize-m1-venv/bin/python -m pip install -r requirements-governance.txt
PYTHON=/tmp/guize-m1-venv/bin/python bash edge/ats/m1-local-up.sh
```

启动器固定 OpenList v4.2.6 的 Linux amd64 发布包及 SHA-256。WSL 无法直接下载时，在宿主机下载同一发布包，再以 `M1_OPENLIST_ARCHIVE=/mnt/c/…/openlist-linux-amd64.tar.gz` 指定文件。若 Maven 不在 PATH，用 `MVN=/实际路径/bin/mvn`。版本来源见 [OpenList v4.2.6](https://github.com/OpenListTeam/OpenList/releases/tag/v4.2.6)。

脚本构建现有本地 M1 应用，启动三个回环进程并运行联验。OpenList 使用临时本地挂载、独立只读 WebDAV 用户及仓库内固定样本。ATS 仅映射 `/media/v1/`，配置禁用 HTTP 缓存及 Range 缓存查写。控制 API 直连应用，媒体请求经 ATS。响应 trace 串联 ATS 入站、转发及应用响应；OpenList 自身访问日志计数每次播放请求的回源 GET。配置及指定访问日志字段写到标准输出。进程和临时数据在测试结束时清理。

回滚本地联验时结束启动器即可。当前应用使用本地 M1 的内存状态与临时会话，正式部署联验见 [M1 验收](../../evidence/GZ-013/m1-acceptance.md)。配置项见 [ATS 9.2 records.config](https://docs.trafficserver.apache.org/en/9.2.x/admin-guide/files/records.config.en.html)。
