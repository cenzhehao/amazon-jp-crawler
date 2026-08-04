"""
Seller profile parser — unified extraction logic for both sync and async Playwright.

The core parsing function `parse_seller_text()` works on plain text, so it can be
unit-tested without a browser. The sync/async wrappers handle Playwright page
interaction.
"""

from __future__ import annotations

import re
from typing import Optional

from .models import SellerInfo
from .constants import SELLER_PROFILE_URL


# ──────────────────────────────────────────────
#  JavaScript snippets (shared by sync & async)
# ──────────────────────────────────────────────

# Extract the "特定商取引法に基づく表記" section text
SELLER_INFO_JS = """
() => {
    let el = document.getElementById('page-section-detail-seller-info');
    if (!el) {
        const divs = document.querySelectorAll('div');
        for (const d of divs) {
            if (d.innerText && d.innerText.includes('特定商取引法') && d.innerText.length < 2000) {
                el = d;
                break;
            }
        }
    }
    return el ? el.innerText : '';
}
"""

FULL_TEXT_JS = "document.body.innerText"

# Combined extraction: returns all fields in one evaluate call
EXTRACT_SELLER_JS = """
() => {
    let el = document.getElementById('page-section-detail-seller-info');
    if (!el) {
        const divs = document.querySelectorAll('div');
        for (const d of divs) {
            if (d.innerText && d.innerText.includes('特定商取引法') && d.innerText.length < 2000) {
                el = d; break;
            }
        }
    }
    let t = el ? el.innerText : '';
    if (!t) t = document.body.innerText;

    const get = (label) => {
        const re = new RegExp(label + '[:：]\\\\s*(.+?)(?:\\\\n|$)', 'i');
        const m = t.match(re);
        return m ? m[1].trim() : '';
    };

    const company = get('販売業者');
    const person = get('運営責任者名');
    const store = get('店舗名');
    let phone = get('電話番号');
    if (!phone) {
        const tm = t.match(/TEL[:：]\\s*([\\+\\d\\-\\s()]+)/);
        if (tm) phone = tm[1].trim();
    }
    if (!phone) {
        const m = t.match(/\\+86[\\d\\-\\s]{8,15}/);
        if (m) phone = m[0].trim();
    }
    const addrMatch = t.match(/住所[:：]\\s*([\\s\\S]*?)(?=\\n[^\\s]|$)/);
    const addr = addrMatch ? addrMatch[1].trim().replace(/\\n/g, ' ') : '';

    return {store_name: store, company: company, person: person, phone: phone, address: addr, raw: t};
}
"""


# ──────────────────────────────────────────────
#  Pure-text parser (testable without browser)
# ──────────────────────────────────────────────

def parse_seller_text(raw_text: str, seller_id: str = "", keyword: str = "") -> Optional[SellerInfo]:
    """
    Parse seller profile text into a SellerInfo object.

    This function is pure (no side effects, no I/O) and can be unit-tested
    with sample HTML/text.

    Returns None if neither store_name nor company was found.
    """
    info = SellerInfo(
        seller_id=seller_id,
        keyword=keyword,
        source_url=SELLER_PROFILE_URL.format(seller_id=seller_id) if seller_id else "",
    )

    if not raw_text:
        return None

    # 店舗名
    m = re.search(r"店舗名[：:\s]*([^\n]+)", raw_text)
    if m:
        info.store_name = m.group(1).strip()

    # 販売業者
    m = re.search(r"販売業者[：:\s]*([^\n]+)", raw_text)
    if m:
        info.company = m.group(1).strip()

    # 運営責任者名
    m = re.search(r"運営責任者名[：:\s]*([^\n]+)", raw_text)
    if m:
        info.person = m.group(1).strip()

    # 電話番号
    m = re.search(r"電話番号[：:\s]*([\+\d\-\s()]+)", raw_text)
    if m:
        info.phone = m.group(1).strip()
    else:
        m = re.search(r"TEL[：:\s]*([\+\d\-\s()]+)", raw_text)
        if m:
            info.phone = m.group(1).strip()

    # Fallback: search for +86 anywhere in the text
    if not info.phone:
        m86 = re.search(r"\+86[\d\-\s]{8,15}", raw_text)
        if m86:
            info.phone = m86.group(0).strip()

    # 住所 (multi-line, capture until next label)
    m = re.search(
        r"住所[：:\s]*(.*?)(?:運営責任者名|店舗名|電話番号|配送料について|その他のポリシー)",
        raw_text, re.DOTALL,
    )
    if m:
        info.address = re.sub(r"\s+", " ", m.group(1).strip())

    return info if (info.store_name or info.company) else None


# ──────────────────────────────────────────────
#  Sync Playwright wrapper
# ──────────────────────────────────────────────

def parse_seller_profile_sync(page, seller_id: str, keyword: str = "") -> Optional[SellerInfo]:
    """
    Navigate to seller profile page and parse it (sync Playwright).

    Includes retry logic (3 attempts) and random delays.
    """
    import random
    import time
    from playwright.sync_api import TimeoutError as PWTimeout

    url = SELLER_PROFILE_URL.format(seller_id=seller_id)

    # Retry up to 3 times
    for attempt in range(3):
        try:
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            break
        except PWTimeout:
            if attempt == 2:
                return None
            time.sleep(random.uniform(3, 5))
        except Exception:
            if attempt == 2:
                return None
            time.sleep(random.uniform(5, 10))

    time.sleep(random.uniform(0.5, 1.0))
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    time.sleep(random.uniform(0.3, 0.5))

    # Extract all fields in one evaluate call
    result = page.evaluate(EXTRACT_SELLER_JS)
    raw_text = result.pop("raw", "")

    # Use the pure parser as fallback if JS extraction missed something
    info = parse_seller_text(raw_text, seller_id=seller_id, keyword=keyword)

    # Override with JS-extracted values if they are more complete
    if info:
        for key in ("store_name", "company", "person", "phone", "address"):
            if result.get(key) and not getattr(info, key):
                setattr(info, key, result[key])

    return info


# ──────────────────────────────────────────────
#  Async Playwright wrapper
# ──────────────────────────────────────────────

async def parse_seller_profile_async(page, seller_id: str, keyword: str = "") -> Optional[SellerInfo]:
    """
    Navigate to seller profile page and parse it (async Playwright).

    Includes retry logic (3 attempts) and random delays.
    """
    import asyncio
    import random
    from playwright.async_api import TimeoutError as PWTimeout

    url = SELLER_PROFILE_URL.format(seller_id=seller_id)

    for attempt in range(3):
        try:
            await page.goto(url, timeout=20000, wait_until="domcontentloaded")
            break
        except PWTimeout:
            if attempt == 2:
                return None
            await asyncio.sleep(random.uniform(3, 5))
        except Exception:
            if attempt == 2:
                return None
            await asyncio.sleep(random.uniform(5, 10))

    await asyncio.sleep(random.uniform(0.5, 1.0))
    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    await asyncio.sleep(random.uniform(0.3, 0.5))

    result = await page.evaluate(EXTRACT_SELLER_JS)
    raw_text = result.pop("raw", "")

    info = parse_seller_text(raw_text, seller_id=seller_id, keyword=keyword)

    if info:
        for key in ("store_name", "company", "person", "phone", "address"):
            if result.get(key) and not getattr(info, key):
                setattr(info, key, result[key])

    return info
