"""
Standalone crawler runner for the Streamlit web app.
Outputs progress as JSON lines to stdout for real-time UI updates.

Usage:
    python crawler_runner.py --keywords "直发器,卷发棒" --pages 2 --products 25

Refactored to use the shared crawler/ package.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

# Ensure the project root is on sys.path so `crawler` package is importable
PROJECT_DIR = Path(__file__).parent.resolve()
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from crawler import (
    USER_AGENTS,
    SafeCache,
    parse_seller_profile_sync,
    search_sellers_sync,
)
from crawler.constants import AMAZON_JP_BASE, SELLER_PROFILE_URL

CACHE_FILE = PROJECT_DIR / "results" / "seller_cache.json"

# Subprocess timeout (seconds). If a crawl takes longer than this,
# the parent (Streamlit) will kill the process. 30 minutes per keyword.
TIMEOUT_PER_KEYWORD = 1800


def emit(data: dict) -> None:
    """Output a JSON line to stdout (flushed immediately)."""
    print(json.dumps(data, ensure_ascii=False), flush=True)


def sleep_random(min_s: float = 1.0, max_s: float = 2.5) -> None:
    time.sleep(random.uniform(min_s, max_s))


def main() -> None:
    ap = argparse.ArgumentParser(description="Amazon Japan +86 seller crawler runner")
    ap.add_argument("--keywords", required=True, help="Comma-separated keywords")
    ap.add_argument("--pages", type=int, default=2, help="Max search pages per keyword")
    ap.add_argument("--products", type=int, default=25, help="Max sellers per keyword")
    args = ap.parse_args()

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]

    emit({"type": "start", "keywords": keywords, "total_keywords": len(keywords)})

    # Use SafeCache — thread-safe with atomic persistence (fixes P0-1)
    cache = SafeCache(CACHE_FILE)
    emit({"type": "log", "msg": f"缓存中已有 {len(cache)} 个卖家记录"})

    all_results: list[dict] = []
    total_timeout = TIMEOUT_PER_KEYWORD * len(keywords)
    start_time = time.time()

    try:
        with sync_playwright() as p:
            ua = random.choice(USER_AGENTS)
            # Memory-optimized launch flags for 512MB containers (Render, Docker)
            launch_args = []
            if os.environ.get("RENDER") or os.environ.get("DOCKER"):
                launch_args = [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--disable-background-networking",
                    "--disable-default-apps",
                    "--disable-sync",
                    "--disable-translate",
                    "--no-first-run",
                    "--disable-background-timer-throttling",
                    "--disable-renderer-backgrounding",
                    "--disable-ipc-flooding-protection",
                ]

            # Proxy support (needed in China to reach Amazon.co.jp)
            proxy_url = (
                os.environ.get("CRAWLER_PROXY")
                or os.environ.get("HTTPS_PROXY")
                or os.environ.get("https_proxy")
                or os.environ.get("HTTP_PROXY")
                or os.environ.get("http_proxy")
                or os.environ.get("ALL_PROXY")
                or os.environ.get("all_proxy")
            )
            launch_kwargs = {"headless": True}
            if launch_args:
                launch_kwargs["args"] = launch_args
            if proxy_url:
                launch_kwargs["proxy"] = {"server": proxy_url}
                emit({"type": "log", "msg": f"  使用代理: {proxy_url}"})

            browser = p.chromium.launch(**launch_kwargs)
            ctx = browser.new_context(
                user_agent=ua,
                locale="ja-JP",
                timezone_id="Asia/Tokyo",
                extra_http_headers={"Accept-Language": "ja,en-US;q=0.9,en;q=0.8"},
            )
            page = ctx.new_page()

            try:
                for kw_idx, keyword in enumerate(keywords, 1):
                    # Check overall timeout (fixes P0-4: subprocess hangs forever)
                    elapsed = time.time() - start_time
                    if elapsed > total_timeout:
                        emit({"type": "error", "msg": f"总超时 ({total_timeout}s)，停止爬取"})
                        break

                    emit({
                        "type": "keyword_start",
                        "keyword": keyword,
                        "index": kw_idx,
                        "total": len(keywords),
                    })
                    emit({"type": "log", "msg": f"\n{'='*40}\n关键词 [{kw_idx}/{len(keywords)}]: {keyword}"})

                    # Search for sellers
                    seller_ids = search_sellers_sync(
                        page, keyword, args.pages, args.products,
                        log=lambda msg: emit({"type": "log", "msg": msg}),
                    )

                    # Filter out cached non-hit sellers
                    new_ids = [
                        sid for sid in seller_ids
                        if sid not in cache or cache.get(sid, {}).get("hit")
                    ]
                    skipped = len(seller_ids) - len(new_ids)
                    if skipped:
                        emit({"type": "log", "msg": f"  缓存跳过 {skipped} 个已知非+86卖家"})

                    emit({"type": "log", "msg": f"  待解析: {len(new_ids)} 个卖家"})

                    if not new_ids:
                        emit({"type": "keyword_done", "keyword": keyword, "hits": 0, "total_sellers": 0})
                        continue

                    # Parse each seller profile sequentially
                    hits = 0
                    for i, sid in enumerate(new_ids, 1):
                        # Per-seller timeout check
                        if time.time() - start_time > total_timeout:
                            emit({"type": "error", "msg": "超时，停止当前关键词"})
                            break

                        emit({
                            "type": "progress",
                            "keyword": keyword,
                            "current": i,
                            "total": len(new_ids),
                            "seller_id": sid,
                        })

                        try:
                            info = parse_seller_profile_sync(page, sid, keyword=keyword)
                        except Exception as e:
                            emit({"type": "log", "msg": f"  [错误] {sid[:12]}...: {str(e)[:60]}"})
                            info = None
                            sleep_random(5, 8)

                        if info:
                            data = info.to_dict()
                            # Update cache (atomic, thread-safe)
                            cache.put(sid, {"hit": True, "keyword": keyword, "data": data})
                            all_results.append(data)
                            hits += 1
                            emit({
                                "type": "hit",
                                "seller_id": sid,
                                "store_name": info.store_name,
                                "phone": info.phone,
                                "keyword": keyword,
                                "msg": f"  ✅ +86命中: {info.store_name[:30]} | {info.phone}",
                            })
                        else:
                            cache.put(sid, {"hit": False, "keyword": keyword})
                            emit({"type": "miss", "seller_id": sid})

                        sleep_random(1.5, 3.0)

                    emit({
                        "type": "keyword_done",
                        "keyword": keyword,
                        "hits": hits,
                        "total_sellers": len(new_ids),
                    })

                    if kw_idx < len(keywords):
                        sleep_random(2, 4)

            finally:
                page.close()
                ctx.close()
                browser.close()

    except Exception as e:
        emit({"type": "error", "msg": f"爬虫异常: {str(e)[:200]}"})

    # Deduplicate results
    seen: dict[str, dict] = {}
    for r in all_results:
        sid = r.get("seller_id", "")
        if sid not in seen:
            seen[sid] = r
    final_results = list(seen.values())

    emit({"type": "done", "total_hits": len(final_results), "results": final_results})


if __name__ == "__main__":
    main()
