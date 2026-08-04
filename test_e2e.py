"""端到端验证：搜索 -> 商品 -> 卖家档案 -> 字段解析"""
import re, time
from playwright.sync_api import sync_playwright

KEYWORD = "直发器"

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        locale="ja-JP",
        timezone_id="Asia/Tokyo",
        extra_http_headers={"Accept-Language": "ja,en-US;q=0.9,en;q=0.8"},
    )
    page = ctx.new_page()

    # Step 1: 搜索
    search_url = f"https://www.amazon.co.jp/s?k={KEYWORD}"
    print(f"[搜索] {search_url}")
    page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
    time.sleep(2)
    page.evaluate("window.scrollTo(0, 1200)")
    time.sleep(1)

    # Step 2: 提取ASIN
    asins = page.evaluate(
        """() => {
            const set = new Set();
            document.querySelectorAll('a[href*="/dp/"]').forEach(a => {
                const m = a.href.match(/\\/dp\\/([A-Z0-9]{10})/);
                if (m) set.add(m[1]);
            });
            return Array.from(set);
        }"""
    )
    print(f"[搜索] 找到 {len(asins)} 个ASIN: {asins[:5]}")

    # Step 3: 遍历前3个商品找卖家
    seller_ids = set()
    for i, asin in enumerate(asins[:3]):
        url = f"https://www.amazon.co.jp/dp/{asin}"
        print(f"\n[商品 {i+1}] {url}")
        try:
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            time.sleep(1.5)

            # bylineInfo
            byline = page.evaluate(
                """() => {
                    const el = document.getElementById('bylineInfo');
                    return el ? el.innerText : '';
                }"""
            )
            print(f"  bylineInfo: {byline}")

            # 找卖家链接
            seller_links = page.evaluate(
                """() => Array.from(document.querySelectorAll('a')).map(a => ({
                    text: (a.innerText || '').trim(),
                    href: a.href || ''
                })).filter(l => /sp\\?seller=/.test(l.href))"""
            )
            print(f"  卖家链接数: {len(seller_links)}")
            for sl in seller_links[:3]:
                print(f"    - {sl['text'][:30]} -> {sl['href']}")
                m = re.search(r"seller=([A-Z0-9]+)", sl["href"])
                if m:
                    seller_ids.add(m.group(1))
        except Exception as e:
            print(f"  [异常] {e}")

    print(f"\n[累计] {len(seller_ids)} 个卖家ID: {list(seller_ids)}")

    # Step 4: 访问第一个卖家档案
    if seller_ids:
        sid = list(seller_ids)[0]
        seller_url = f"https://www.amazon.co.jp/sp?seller={sid}"
        print(f"\n[档案] {seller_url}")
        page.goto(seller_url, timeout=30000, wait_until="domcontentloaded")
        time.sleep(2)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1)

        text = page.evaluate("document.body.innerText")
        print(f"  档案页文本长度: {len(text)}")
        print(f"  档案页前800字:\n{text[:800]}")
        print("---")
        for label in ["会社名", "商号", "代表者", "運営責任者", "電話番号", "電話", "所在地", "住所", "事業"]:
            if label in text:
                idx = text.index(label)
                snippet = text[idx : idx + 80].replace("\n", " | ")
                print(f"  [{label}] {snippet}")

        # 找 +86
        m86 = re.search(r"\+86[\d\-\s]{8,15}", text)
        if m86:
            print(f"\n  >>> 发现 +86 电话: {m86.group(0)} <<<")
        else:
            print("\n  [未发现 +86 电话]")

    b.close()
    print("\n[完成]")
