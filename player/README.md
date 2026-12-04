# Guize 播放器骨架

`registerGuizePlayer()` 注册无框架依赖的 `<guize-player>`。挂载后由宿主调用 `player.open(request, transport)`。请求使用 GZ-005 的 `PlaybackRequest`，并带上宿主选择的资产标识。

`transport.createPlan(request, { signal })` 发起对应的播放计划请求，返回 `{ status, body }`。宿主管理会话、幂等键与 CSRF。201 使用冻结的播放计划，202 发出 `guize-playback-queued`，交由宿主跟踪任务并在就绪后重新获取计划。

`transport.attach(video, plan, { signal })` 接管媒体装载。宿主按网关协议处理授权和所选的 Range、HLS 或 DASH 适配，信号中止时释放请求、对象 URL 和适配器。组件只在媒体加载后显示就绪。切换资产、主动关闭或卸载会取消上一条播放并释放媒体。

本目录使用浏览器生成的合成媒体检查组件行为。编解码、真实播放网关、权限与撤权、管理端框架接入均在各自集成任务验收。
