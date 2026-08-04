"""Browser setup helpers — unified Playwright browser configuration."""

from __future__ import annotations

import os
import random

from .constants import USER_AGENTS


def random_user_agent() -> str:
    """Return a random User-Agent string."""
    return random.choice(USER_AGENTS)


# ──────────────────────────────────────────────
#  Low-memory Chromium flags (for 512MB containers)
# ──────────────────────────────────────────────
LOW_MEM_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-default-apps",
    "--disable-components",
    "--disable-sync",
    "--disable-translate",
    "--no-first-run",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
    "--disable-ipc-flooding-protection",
    "--mem-pressure-system-reserved-kb=200000",
]


def _browser_context_kwargs(ua: str | None = None) -> dict:
    """Common keyword arguments for browser.new_context()."""
    return {
        "user_agent": ua or random_user_agent(),
        "locale": "ja-JP",
        "timezone_id": "Asia/Tokyo",
        "viewport": {
            "width": 1366 + random.randint(-100, 100),
            "height": 800 + random.randint(-50, 50),
        },
        "extra_http_headers": {"Accept-Language": "ja,en-US;q=0.9,en;q=0.8"},
    }


def _get_proxy() -> dict | None:
    """
    Detect proxy from environment variables.

    Priority:
      1. CRAWLER_PROXY  (explicit, e.g. "http://127.0.0.1:7897")
      2. HTTPS_PROXY / https_proxy
      3. HTTP_PROXY  / http_proxy
      4. ALL_PROXY   / all_proxy

    Returns None if no proxy is set (e.g. on Render cloud).
    """
    proxy_url = (
        os.environ.get("CRAWLER_PROXY")
        or os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("HTTP_PROXY")
        or os.environ.get("http_proxy")
        or os.environ.get("ALL_PROXY")
        or os.environ.get("all_proxy")
    )
    if proxy_url:
        return {"server": proxy_url}
    return None


def _launch_kwargs() -> dict:
    """Chromium launch kwargs with memory optimization flags and proxy."""
    kwargs = {"headless": True}
    # Always use low-memory args in containers (Render, Docker, etc.)
    if os.environ.get("RENDER") or os.environ.get("DOCKER"):
        kwargs["args"] = LOW_MEM_ARGS
    # Proxy support (needed in China to reach Amazon.co.jp)
    proxy = _get_proxy()
    if proxy:
        kwargs["proxy"] = proxy
    return kwargs


# ──────────────────────────────────────────────
#  Sync
# ──────────────────────────────────────────────

def make_browser_sync(p) -> tuple:
    """
    Launch a Chromium browser and create a context (sync Playwright).

    Usage:
        with sync_playwright() as p:
            browser, context = make_browser_sync(p)
            page = context.new_page()
            ...
            browser.close()
    """
    ua = random_user_agent()
    browser = p.chromium.launch(**_launch_kwargs())
    context = browser.new_context(**_browser_context_kwargs(ua))
    return browser, context


# ──────────────────────────────────────────────
#  Async
# ──────────────────────────────────────────────

async def make_browser_async(p) -> tuple:
    """
    Launch a Chromium browser and create a context (async Playwright).

    Usage:
        async with async_playwright() as p:
            browser, context = await make_browser_async(p)
            page = await context.new_page()
            ...
            await browser.close()
    """
    ua = random_user_agent()
    browser = await p.chromium.launch(**_launch_kwargs())
    context = await browser.new_context(**_browser_context_kwargs(ua))
    return browser, context
