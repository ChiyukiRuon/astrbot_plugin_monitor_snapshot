# AstrBot 服务器状态快照

发送 `status` 即可获取监控网页的 PNG 截图。命令前缀沿用 AstrBot 设置，例如前缀为 `!` 时发送 `!status`。

1. 在 Compose 中将 `ghcr.io/browserless/chromium:latest` 作为名为 `browserless` 的服务加入 AstrBot 所在网络。为 Browserless 设置环境变量 `TOKEN`，为 AstrBot 设置值相同的 `BROWSERLESS_TOKEN`，再运行 `docker compose up -d browserless astrbot`。插件默认通过内网地址 `http://browserless:3000` 访问服务，其他部署可通过 AstrBot 环境变量 `BROWSERLESS_URL` 指定服务根地址。
2. 在 AstrBot 中安装或重载本插件。
3. 打开 AstrBot 管理面板的插件配置，在「监控页面地址」中填写监控页的完整地址并保存。截图使用独立的浏览器会话，页面应支持直接访问。
4. 「截图大小」留空时，浏览器以默认桌面视口排版并截取完整网页，包括需要滚动的内容。填入 `1280x720` 等尺寸时，网页按该尺寸排版并截取可见区域。
5. 对异步加载的仪表盘，可填写「图表就绪元素」，选择数据绘制完成后才可见的元素。若页面在图表完成时设置了 `data-chart-ready="true"`，可填写 `[data-chart-ready="true"]`。插件默认在页面加载后等待 1500 毫秒，再等该元素可见，最多再等 15 秒。没有就绪标记时，可按实际加载时长调大等待时间。
6. 「截图缓存时间（分钟）」默认是 5。从成功截图时开始计时，过期后下一次 `status` 会重新截图。设为 0 可关闭缓存。所有对话共享当前插件实例的缓存，重载插件后缓存清空。
