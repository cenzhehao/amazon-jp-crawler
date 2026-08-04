"""
Unified batch crawler — replaces batch_100.py, batch_parallel.py,
batch_parallel2.py, and batch_optimized.py.

Features:
  - Async mode with configurable concurrency (default 4)
  - Seller cache (in-memory, flushed to disk periodically — no race conditions)
  - Progress tracking with atomic writes (crash-safe)
  - Break/resume support (skips already-completed keywords)
  - Keywords from command line or file
  - Styled Excel output

Usage:
    # Basic: use default keywords
    python batch_crawl.py

    # Custom keywords
    python batch_crawl.py 直发器 卷发棒 ドライヤー

    # From file + custom settings
    python batch_crawl.py --file keywords.txt --concurrency 6 --pages 3 --products 30

    # With target count (stop after N +86 hits)
    python batch_crawl.py --target 100
"""

from __future__ import annotations

import argparse
import asyncio
import random
import sys
from pathlib import Path

# Ensure project root is on sys.path
PROJECT_DIR = Path(__file__).parent.resolve()
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from playwright.async_api import async_playwright

from crawler import (
    DEFAULT_CONCURRENCY,
    DEFAULT_MAX_PAGES,
    DEFAULT_MAX_PRODUCTS,
    AsyncSafeCache,
    SafeProgress,
    SellerInfo,
    export_to_excel,
    make_browser_async,
    parse_seller_profile_async,
    search_sellers_async,
    extract_seller_ids_async,
)

# ── Default keywords (if none provided) ──
DEFAULT_KEYWORDS = [
    "直发器", "ヘアアイロン", "卷发棒", "ストレートヘアアイロン",
    "ヘアドライヤー", "ドライヤー", "カールヘアアイロン", "髪 巻く アイロン",
    "ヘアビューティー", "ヘアブラシ", "ヘアケア", "シャワーヘッド",
    "美容器", "フェイスローラー", "美顔器",
    "コードレスヘアアイロン", "マイナスイオン ドライヤー",
    "ヘアカール", "アイロン 美容", "ヘアーアイロン",
]

CACHE_FILE = PROJECT_DIR / "results" / "seller_cache.json"
PROGRESS_FILE = PROJECT_DIR / "results" / "progress.json"
OUTPUT_FILE = PROJECT_DIR / "results" / "最终合并_+86中国卖家.xlsx"


async def process_keyword(
    browser,
    keyword: str,
    cache: AsyncSafeCache,
    progress: SafeProgress,
    max_pages: int,
    max_products: int,
    concurrency: int,
) -> list[dict]:
    """
    Process a single keyword: search → filter sellers → parse profiles.

    Returns list of +86 hit results (as dicts).
    """
    ctx = await browser.new_context(
        user_agent=random.choice(
            [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            ]
        ),
        locale="ja-JP",
        timezone_id="Asia/Tokyo",
        extra_http_headers={"Accept-Language": "ja,en-US;q=0.9,en;q=0.8"},
    )
    search_page = await ctx.new_page()

    try:
        print(f"\n{'='*60}")
        print(f"[关键词] {keyword}")
        print(f"{'='*60}")

        # Step 1: Search for sellers
        seller_ids = await search_sellers_async(
            search_page, keyword, max_pages, max_products,
            log=lambda msg: print(msg),
        )

        # Step 2: Filter out cached non-hit sellers
        new_ids = [
            sid for sid in seller_ids
            if sid not in cache or cache.get(sid, {}).get("hit")
        ]
        skipped = len(seller_ids) - len(new_ids)
        if skipped:
            print(f"  [缓存跳过] {skipped} 个已知非+86卖家")

        print(f"  待解析: {len(new_ids)} 个卖家")

        if not new_ids:
            return []

        # Step 3: Parse seller profiles (concurrent with semaphore)
        sem = asyncio.Semaphore(concurrency)
        results: list[dict] = []
        total = len(new_ids)
        done = [0]  # mutable counter for closure

        async def worker(sid: str):
            async with sem:
                page = await ctx.new_page()
                try:
                    info = await parse_seller_profile_async(page, sid, keyword=keyword)
                    done[0] += 1

                    if not info:
                        cache.put(sid, {"hit": False, "keyword": keyword})
                        print(f"  [{done[0]}/{total}] {sid[:12]}... [失败]")
                    elif info.is_plus86:
                        data = info.to_dict()
                        cache.put(sid, {"hit": True, "keyword": keyword, "data": data})
                        results.append(data)
                        print(f"  [{done[0]}/{total}] {sid[:12]}... +86! {info.store_name[:25]}")
                    else:
                        cache.put(sid, {"hit": False, "keyword": keyword})
                        phone_short = info.phone[:15] if info.phone else "无"
                        print(f"  [{done[0]}/{total}] {sid[:12]}... 跳({phone_short})")

                    progress.add_processed(sid)
                except Exception as e:
                    done[0] += 1
                    print(f"  [{done[0]}/{total}] {sid[:12]}... [异常: {str(e)[:40]}]")
                finally:
                    await page.close()

        tasks = [worker(sid) for sid in new_ids]
        await asyncio.gather(*tasks)

        # Flush cache after each keyword (atomic write)
        cache.flush()

        return results

    finally:
        await search_page.close()
        await ctx.close()


async def run_async(
    keywords: list[str],
    max_pages: int = DEFAULT_MAX_PAGES,
    max_products: int = DEFAULT_MAX_PRODUCTS,
    concurrency: int = DEFAULT_CONCURRENCY,
    target: int = 0,
    output: str = str(OUTPUT_FILE),
):
    """
    Main async entry point.

    Args:
        keywords: list of search keywords
        max_pages: search result pages per keyword
        max_products: max sellers per keyword
        concurrency: concurrent browser tabs
        target: stop after N +86 hits (0 = no limit)
        output: output Excel path
    """
    # Initialize cache and progress (atomic, crash-safe)
    cache = AsyncSafeCache(CACHE_FILE)
    progress = SafeProgress(PROGRESS_FILE)

    # Resume from previous run
    done_kws = progress.done_keywords
    all_results = {r["seller_id"]: r for r in progress.results}

    print(f"[断点恢复] 已处理 {len(progress.processed_sellers)} 卖家, "
          f"{len(all_results)} 个+86, {len(done_kws)} 个关键词完成")
    print(f"[缓存] {len(cache)} 个卖家记录")
    print(f"[并发] {concurrency} 个标签页同时抓取")

    remaining = [kw for kw in keywords if kw not in done_kws]
    print(f"[待处理] {len(remaining)} 个关键词: {remaining}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        try:
            for kw_idx, kw in enumerate(remaining, 1):
                # Check target
                if target > 0 and len(all_results) >= target:
                    print(f"\n[达标] {len(all_results)} 个+86卖家，停止。")
                    break

                print(f"\n[关键词 {kw_idx}/{len(remaining)}] {kw}  (当前: {len(all_results)}个+86)")

                hits = await process_keyword(
                    browser, kw, cache, progress,
                    max_pages, max_products, concurrency,
                )

                # Merge hits
                for r in hits:
                    all_results[r["seller_id"]] = r

                progress.set_results(list(all_results.values()))
                progress.mark_keyword_done(kw)
                progress.save()  # atomic write

                print(f"  [累计] {len(all_results)} 个+86卖家")

                # Save intermediate Excel
                if all_results:
                    export_to_excel(list(all_results.values()), output)
                    print(f"  [已保存] {output}")

                # Rest between keywords
                await asyncio.sleep(random.uniform(2, 4))

        finally:
            await browser.close()

    # Final output
    if all_results:
        export_to_excel(list(all_results.values()), output)

    # Summary
    print(f"\n{'='*60}")
    print(f"[完成] {len(all_results)} 个+86卖家 -> {output}")
    print(f"{'='*60}")

    # Category breakdown
    cats: dict[str, int] = {}
    for r in all_results.values():
        cat = r.get("keyword", "") or "其他"
        cats[cat] = cats.get(cat, 0) + 1
    for k, v in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}家")

    print(f"缓存卖家总数: {len(cache)}个")


def load_keywords_from_file(path: str) -> list[str]:
    """Load keywords from a text file (one per line, # = comment)."""
    p = Path(path)
    if not p.exists():
        print(f"[警告] 关键词文件不存在: {path}")
        return []
    return [
        line.strip()
        for line in p.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def main():
    ap = argparse.ArgumentParser(description="Unified Amazon Japan +86 seller batch crawler")
    ap.add_argument("keywords", nargs="*", help="Search keywords (space-separated)")
    ap.add_argument("--file", "-f", help="Load keywords from a text file")
    ap.add_argument("--concurrency", "-c", type=int, default=DEFAULT_CONCURRENCY,
                    help=f"Concurrent browser tabs (default: {DEFAULT_CONCURRENCY})")
    ap.add_argument("--pages", "-p", type=int, default=DEFAULT_MAX_PAGES,
                    help=f"Search result pages per keyword (default: {DEFAULT_MAX_PAGES})")
    ap.add_argument("--products", "-n", type=int, default=DEFAULT_MAX_PRODUCTS,
                    help=f"Max sellers per keyword (default: {DEFAULT_MAX_PRODUCTS})")
    ap.add_argument("--target", "-t", type=int, default=0,
                    help="Stop after N +86 hits (0 = no limit)")
    ap.add_argument("--output", "-o", default=str(OUTPUT_FILE),
                    help=f"Output Excel path (default: {OUTPUT_FILE})")
    args = ap.parse_args()

    # Gather keywords: file + command line
    keywords = []
    if args.file:
        keywords.extend(load_keywords_from_file(args.file))
    if args.keywords:
        keywords.extend(args.keywords)
    if not keywords:
        keywords = DEFAULT_KEYWORDS

    # Deduplicate while preserving order
    seen = set()
    keywords = [k for k in keywords if not (k in seen or seen.add(k))]

    print(f"关键词: {len(keywords)} 个 | 每词最多 {args.products} 卖家 | "
          f"并发: {args.concurrency} | 目标: {args.target or '无限'}")
    print(f"关键词列表: {keywords}")

    asyncio.run(run_async(
        keywords=keywords,
        max_pages=args.pages,
        max_products=args.products,
        concurrency=args.concurrency,
        target=args.target,
        output=args.output,
    ))


if __name__ == "__main__":
    main()
