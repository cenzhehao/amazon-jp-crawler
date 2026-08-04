"""
Search and seller ID extraction — unified for sync and async Playwright.
"""

from __future__ import annotations

import random
import time
from typing import List
from urllib.parse import quote_plus

from .constants import AMAZON_JP_BASE


# ──────────────────────────────────────────────
#  JavaScript snippets
# ──────────────────────────────────────────────

# Extract seller IDs from search results page
EXTRACT_SELLERS_FROM_SEARCH_JS = """
() => {
    const ids = new Set();
    document.querySelectorAll('a').forEach(a => {
        const m = a.href.match(/[?&]seller=([A-Z0-9]{3,})/);
        if (m) ids.add(m[1]);
    });
    return Array.from(ids);
}
"""

# Extract seller IDs from product page
EXTRACT_SELLERS_FROM_PRODUCT_JS = """
() => {
    const ids = new Set();
    document.querySelectorAll('a[href*="seller="]').forEach(a => {
        const m = a.href.match(/seller=([A-Z0-9]+)/);
        if (m) ids.add(m[1]);
    });
    return Array.from(ids);
}
"""

# Extract ASINs from search results
EXTRACT_ASINS_JS = """
() => {
    const set = new Set();
    document.querySelectorAll('a[href*="/dp/"]').forEach(a => {
        const m = a.href.match(/\\/dp\\/([A-Z0-9]{10})/);
        if (m) set.add(m[1]);
    });
    return Array.from(set);
}
"""


# ──────────────────────────────────────────────
#  Sync versions
# ──────────────────────────────────────────────

def search_sellers_sync(page, keyword: str, max_pages: int = 2, max_products: int = 25,
                        log=None) -> List[str]:
    """
    Search Amazon Japan for *keyword*, return list of seller IDs.

    Two-step process (matches original crawler logic):
      1. Search → collect ASINs (product IDs) from result pages
      2. Visit each product page → extract seller IDs

    Args:
        page: Playwright Page (sync)
        keyword: search keyword
        max_pages: number of search result pages to scan
        max_products: max seller IDs to return
        log: optional callable for log messages
    """
    from playwright.sync_api import TimeoutError as PWTimeout

    # ── Step 1: Collect ASINs from search results ──
    asins = set()
    for pg in range(1, max_pages + 1):
        url = f"{AMAZON_JP_BASE}/s?k={quote_plus(keyword)}&page={pg}"
        try:
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
        except PWTimeout:
            if log:
                log(f"  Page {pg} timeout, skipping")
            continue
        except Exception as e:
            if log:
                log(f"  Page {pg} error: {str(e)[:60]}")
            continue

        time.sleep(random.uniform(0.5, 1.5))

        # Scroll to load more content
        for _ in range(2):
            page.evaluate("window.scrollBy(0, window.innerHeight * 1.5)")
            time.sleep(random.uniform(0.3, 0.6))

        page_asins = page.evaluate(EXTRACT_ASINS_JS)
        asins.update(page_asins)
        if log:
            log(f"  Page {pg}: +{len(page_asins)} ASINs (total {len(asins)})")

    if log:
        log(f"  搜索到 {len(asins)} 个商品，开始提取卖家ID...")

    # ── Step 2: Visit product pages to extract seller IDs ──
    seller_ids = set()
    for i, asin in enumerate(asins, 1):
        if len(seller_ids) >= max_products:
            break
        ids = extract_seller_ids_sync(page, asin)
        before = len(seller_ids)
        seller_ids.update(ids)
        if log and ids:
            log(f"  Product {i}/{len(asins)} ({asin}): +{len(ids)} sellers (total {len(seller_ids)})")
        elif log and i % 5 == 0:
            log(f"  Product {i}/{len(asins)} ({asin}): no sellers found")

    return list(seller_ids)[:max_products]


def extract_seller_ids_sync(page, asin: str) -> List[str]:
    """
    Visit a product page and extract seller IDs from it.

    Args:
        page: Playwright Page (sync)
        asin: Amazon ASIN (10-char product ID)
    """
    from playwright.sync_api import TimeoutError as PWTimeout

    url = f"{AMAZON_JP_BASE}/dp/{asin}"
    try:
        page.goto(url, timeout=20000, wait_until="domcontentloaded")
    except (PWTimeout, Exception):
        return []

    time.sleep(random.uniform(0.3, 0.8))
    page.evaluate("window.scrollTo(0, 800)")
    time.sleep(random.uniform(0.2, 0.4))

    ids = page.evaluate(EXTRACT_SELLERS_FROM_PRODUCT_JS)

    # Fallback: scroll to bottom and try again
    if not ids:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(random.uniform(0.3, 0.5))
        ids = page.evaluate(EXTRACT_SELLERS_FROM_PRODUCT_JS)

    return ids


# ──────────────────────────────────────────────
#  Async versions
# ──────────────────────────────────────────────

async def search_sellers_async(page, keyword: str, max_pages: int = 2, max_products: int = 25,
                               log=None) -> List[str]:
    """Async version of search_sellers_sync. Two-step: ASINs → seller IDs."""
    import asyncio
    from playwright.async_api import TimeoutError as PWTimeout

    # ── Step 1: Collect ASINs from search results ──
    asins = set()
    for pg in range(1, max_pages + 1):
        url = f"{AMAZON_JP_BASE}/s?k={quote_plus(keyword)}&page={pg}"
        try:
            await page.goto(url, timeout=20000, wait_until="domcontentloaded")
        except PWTimeout:
            if log:
                log(f"  Page {pg} timeout, skipping")
            continue
        except Exception as e:
            if log:
                log(f"  Page {pg} error: {str(e)[:60]}")
            continue

        await asyncio.sleep(random.uniform(0.5, 1.5))

        for _ in range(2):
            await page.evaluate("window.scrollBy(0, window.innerHeight * 1.5)")
            await asyncio.sleep(random.uniform(0.3, 0.6))

        page_asins = await page.evaluate(EXTRACT_ASINS_JS)
        asins.update(page_asins)
        if log:
            log(f"  Page {pg}: +{len(page_asins)} ASINs (total {len(asins)})")

    if log:
        log(f"  搜索到 {len(asins)} 个商品，开始提取卖家ID...")

    # ── Step 2: Visit product pages to extract seller IDs ──
    seller_ids = set()
    for i, asin in enumerate(asins, 1):
        if len(seller_ids) >= max_products:
            break
        ids = await extract_seller_ids_async(page, asin)
        seller_ids.update(ids)
        if log and ids:
            log(f"  Product {i}/{len(asins)} ({asin}): +{len(ids)} sellers (total {len(seller_ids)})")
        elif log and i % 5 == 0:
            log(f"  Product {i}/{len(asins)} ({asin}): no sellers found")

    return list(seller_ids)[:max_products]


async def extract_seller_ids_async(page, asin: str) -> List[str]:
    """Async version of extract_seller_ids_sync."""
    import asyncio
    from playwright.async_api import TimeoutError as PWTimeout

    url = f"{AMAZON_JP_BASE}/dp/{asin}"
    try:
        await page.goto(url, timeout=15000, wait_until="domcontentloaded")
    except (PWTimeout, Exception):
        return []

    await asyncio.sleep(random.uniform(0.2, 0.5))
    await page.evaluate("window.scrollTo(0, 800)")
    await asyncio.sleep(random.uniform(0.15, 0.3))

    ids = await page.evaluate(EXTRACT_SELLERS_FROM_PRODUCT_JS)

    if not ids:
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(random.uniform(0.2, 0.4))
        ids = await page.evaluate(EXTRACT_SELLERS_FROM_PRODUCT_JS)

    return ids
