# Guize 播放器

## 本地 M1 Range 播放

先启动本地 M1 Java 应用和 ATS，登记并同步含 H.264 MP4 的资产，然后启动播放器入口。用实际监听地址和端口替换示例值。

```sh
node player/serve.mjs --api-base http://127.0.0.1:8080/api/v1/ --media-base http://127.0.0.1:8081/media/v1/
```

在支持 Service Worker 和 H.264 的浏览器里打开 `http://127.0.0.1:4173/`。填写资产 ID 和该本地实例的用户会话凭据，点击「加载视频」，再使用视频控件播放或拖动进度。默认 API 上游为 `http://127.0.0.1:8080/api/v1/`，默认媒体上游为 ATS 的 `http://127.0.0.1:8081/media/v1/`。

页面在 `index.html` 的 `data-api-base` 和 `data-media-base` 使用同源路径。回环入口按启动参数把版本查询和播放计划请求发给 Java，把媒体请求发给 ATS。页面查出最新 AssetVersion，再用新幂等键请求与该版本绑定的 Range 播放计划。Service Worker 为该页面的原生视频请求添加会话与播放授权请求头，把开放式 Range 约束到 64 KiB 窗口。会话和授权留在当前页面内存。播放器构建输出位于 `player/dist/`，静态部署需要 HTTPS 或本机回环，以及同源的控制 API 和 ATS 转发路由。

播放器最迟每 15 秒读取一个字节以检查当前授权，临近到期时先验证旧授权，再对同一版本续签并恢复位置及播放状态。收到授权拒绝或到期即暂停并清空视频，显示「授权已失效」。用户可手动重新加载。页面可见性恢复时也会检查本地到期时间。

`npm test --prefix player` 运行 Node 测试，`npm run build --prefix player` 构建静态页面。[本地端到端验证与结果](../evidence/GZ-013/m1-acceptance.md)。

## 宿主组件

`registerGuizePlayer()` 注册无框架依赖的 `<guize-player>`。挂载后由宿主调用 `player.open(request, transport)`。请求使用 GZ-005 的 `PlaybackRequest`，并带上宿主选择的资产标识。

`transport.createPlan(request, { signal })` 发起对应的播放计划请求，返回 `{ status, body }`。宿主管理会话、幂等键与 CSRF。201 使用冻结的播放计划，202 发出 `guize-playback-queued`，交由宿主跟踪任务并在就绪后重新获取计划。

`transport.attach(video, plan, { signal })` 接管媒体装载。宿主按网关协议处理授权和所选的 Range、HLS 或 DASH 适配，信号中止时释放请求、对象 URL 和适配器。组件只在媒体加载后显示就绪。切换资产、主动关闭或卸载会取消上一条播放并释放媒体。

本目录使用浏览器生成的合成媒体检查组件行为。编解码、真实播放网关、权限与撤权、管理端框架接入均在各自集成任务验收。
