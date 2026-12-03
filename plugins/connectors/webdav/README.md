# 本地 WebDAV 来源连接器

从插件目录运行 `python build_package.py guize-webdav.pyz`。使用 `python guize-webdav.pyz --config settings.json` 启动。服务从本机回环 `/health` 报告四项实际可用能力，控制面按现有插件启动契约探测。

用 `python -m unittest discover -s tests` 运行独立回归。

构建固定了 ZIP 元数据。当前已在 Windows 与 Linux 复算同一制品摘要。

配置包含 `sourceUrl`、`probeLocator`、`probeContentBase64` 和 `healthPort`。本地验证使用回环 OpenList，探测文件是明确配置的小型已知对象。配置路径使用解码后的 DAV 目录名，目录和定位符按路径段编码。宿主从其凭据配置提供 `GUIZE_WEBDAV_BASIC_USER` 和 `GUIZE_WEBDAV_BASIC_PASSWORD`。

`guize_webdav` 提供目录发现、版本元数据、限定字节区间和完整传输。使用强 ETag 绑定各段，完整文件在调用方指定的暂存目录校验并落盘。普通 WebDAV 的定位符和 ETag 各自用于寻址和版本判断，稳定对象身份由上层管理。

健康探测的各项读取共用 650 毫秒截止时间，逾期时中断探测连接，本次只报告截止时间内已观察到的能力。健康检查的目录元数据限制为 64 KiB，适用于已配置的小型探测目录。

发行包独立携带传输模块。历史实验使用 POC-005 Git 对象 `7ffe4ade0343aeaf3ead976fbd0e5cb5e601dd22`。当前模块在其基础上加入 DAV 前缀编码和探测期间的连接截止时间，两者的验证回执分别保留。资产入库、访问控制、ATS 播放及发布时的固定制品验证由各自集成任务承接。
