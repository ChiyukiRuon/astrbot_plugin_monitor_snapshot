import asyncio
import os
import re
from time import monotonic
from urllib.parse import urlsplit

import aiohttp
from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import Image
from astrbot.api.star import Context, Star


def capture_options(config: AstrBotConfig):
    url = (config.get("page_url") or "").strip()
    if not url:
        raise ValueError("请先在插件配置中填写监控页面地址。")
    address = urlsplit(url)
    if address.scheme not in ("http", "https") or not address.hostname:
        raise ValueError("监控页面地址必须是完整的 HTTP 或 HTTPS 地址。")

    size = (config.get("screenshot_size") or "").strip()
    if not size:
        return url, None
    match = re.fullmatch(r"([1-9][0-9]{0,3})\s*[xX×]\s*([1-9][0-9]{0,3})", size)
    if not match:
        raise ValueError("截图大小请填写为 宽x高，例如 1280x720，每边为 1 至 9999 像素。")
    return url, {"width": int(match[1]), "height": int(match[2])}


async def capture(url, viewport, ready_selector, delay_ms):
    endpoint = os.getenv("BROWSERLESS_URL", "http://browserless:3000").rstrip("/")
    token = os.getenv("BROWSERLESS_TOKEN")
    payload = {
        "url": url,
        "viewport": viewport or {"width": 1280, "height": 720},
        "options": {"type": "png", "fullPage": viewport is None},
        "gotoOptions": {"waitUntil": "load", "timeout": 30000},
        "waitForTimeout": delay_ms,
    }
    if ready_selector:
        payload["waitForSelector"] = {"selector": ready_selector, "visible": True, "timeout": 15000}
    params = {"timeout": "60000"}
    if token:
        params["token"] = token
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=65)) as session:
        async with session.post(
            f"{endpoint}/screenshot",
            params=params,
            json=payload,
            headers={"Accept": "image/png"},
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise ValueError(f"Browserless 截图失败（HTTP {response.status}）。")
            page_status = response.headers.get("X-Response-Code", "")
            if page_status.isdigit() and int(page_status) >= 400:
                raise ValueError(f"监控页面访问失败（HTTP {page_status}）。")
            png = await response.read()
            if not png.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Browserless 返回的数据不是 PNG 图片。")
            return png


class MonitorSnapshot(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config
        self.capture_lock = asyncio.Lock()
        self.cached_snapshot = None

    @filter.command("status")
    async def status(self, event: AstrMessageEvent):
        """发送监控网页的当前状态快照。"""
        try:
            url, viewport = capture_options(self.config)
            ready_selector = (self.config.get("ready_selector") or "").strip()
            delay_ms = self.config.get("delay_ms", 1500)
            if type(delay_ms) is not int or not 0 <= delay_ms <= 10000:
                raise ValueError("等待时间须为 0 至 10000 之间的整数（毫秒）。")
            cache_minutes = self.config.get("cache_minutes", 5)
            if type(cache_minutes) is not int or cache_minutes < 0:
                raise ValueError("截图缓存时间须为非负整数（分钟）。")
        except ValueError as error:
            yield event.plain_result(str(error))
            return
        if self.capture_lock.locked():
            yield event.plain_result("正在生成状态快照，请稍后再试。")
            return
        async with self.capture_lock:
            try:
                options = (url, viewport, ready_selector, delay_ms)
                if self.cached_snapshot is not None:
                    previous_options, captured_at, png = self.cached_snapshot
                    if previous_options != options or monotonic() - captured_at >= cache_minutes * 60:
                        self.cached_snapshot = None
                if self.cached_snapshot is None:
                    png = await capture(*options)
                    if cache_minutes:
                        self.cached_snapshot = (options, monotonic(), png)
                result = event.chain_result([Image.fromBytes(png)])
            except TimeoutError:
                result = event.plain_result("监控页面加载或截图超时，请稍后再试。")
            except ValueError as error:
                result = event.plain_result(str(error))
            except aiohttp.ClientError as error:
                logger.warning("Browserless 请求失败 (%s)", type(error).__name__)
                result = event.plain_result("无法连接截图服务，请检查 Browserless 容器和网络。")
        yield result
