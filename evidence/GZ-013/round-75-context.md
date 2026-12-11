# GZ-013 第 75 轮浏览器播放器

[Issue #563](https://github.com/ElectricDogCN/Guize/issues/563) · [Task Spec](../../specs/tasks/GZ-013.md) · [模块所有权](../../specs/designs/module-ownership.yaml) · [媒体设计](../../docs/09-media-av1-and-streaming.md) · [OpenAPI 播放计划](../../contracts/openapi/playback/paths.yaml)

- 基线为实际主线 `497baa3c90866aed9e25ff9aa2dc25d5fff1fb6e`。沿用登记分支 `chore/GZ-013-m1-webdav-playback`、现有角色和租约，任务继续处于 `in_progress`。
- 输入是本地 M1 用户会话、资产 ID、现有版本查询及播放计划。输出是 MOD-PLAYER 拥有的无框架浏览器页面及验证证据。写范围为 `player/**`、`tests/e2e/m1/**` 和 `evidence/GZ-013/**`。API、工作流、表和部署配置均在写范围外。
- 签发要求绑定版本的请求，播放器查询资产版本后请求同一版本的 Range 计划。媒体授权要求两个请求头，由同源 Service Worker 为原生 video 请求设置。回环入口按启动配置向 API 和 ATS 转发固定路由。会话和媒体授权仅留在当前页面内存和各自请求头中。
- 浏览器运行验收需要原生进度跳转产生新的媒体 Range，经 ATS 获得 206，并比对 Content-Range 和源切片字节。续签须用新的幂等键保留当前时间、播放或暂停状态及版本；撤销和未成功续签时到期须暂停并显示「授权已失效」。缓存住的媒体通过定时主动验权及时发现撤销。
- 样本使用 FFmpeg 生成固定参数的合成 H.264 MP4，头部可直接读取并包含多个关键帧。以脚本生成的本轮文件为字节比较基准，不替换第 73、74 轮的固定文件。浏览器从尚未请求的区间跳到中段，保留实际 Range、206、字节摘要和截图。
- 验证使用 `npm test --prefix player`、`npm run build --prefix player`、本地 Playwright/Chromium + OpenList + ATS、登记范围检查及官方 CI。释放临时浏览器、应用和入口进程即可回滚本地运行，版本回退为撤销本轮实现提交。
