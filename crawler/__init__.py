"""
Amazon Japan +86 Seller Crawler - Shared Module Package.

All crawler scripts should import from this package instead of duplicating logic.

Usage:
    from crawler import SafeCache, SafeProgress, SellerInfo, parse_seller_text
    from crawler import search_sellers_sync, extract_seller_ids_sync
    from crawler import export_to_excel, create_excel_bytes
    from crawler import make_browser_sync, make_browser_async, USER_AGENTS
"""

from .constants import (
    USER_AGENTS,
    DEFAULT_CONCURRENCY,
    DEFAULT_MAX_PAGES,
    DEFAULT_MAX_PRODUCTS,
    AMAZON_JP_BASE,
    SELLER_PROFILE_URL,
    CATEGORY_PATTERNS,
)
from .models import SellerInfo
from .storage import (
    atomic_write_json,
    load_json,
    SafeCache,
    SafeProgress,
    AsyncSafeCache,
)
from .parser import (
    parse_seller_text,
    SELLER_INFO_JS,
    FULL_TEXT_JS,
    parse_seller_profile_sync,
    parse_seller_profile_async,
)
from .scraper import (
    search_sellers_sync,
    search_sellers_async,
    extract_seller_ids_sync,
    extract_seller_ids_async,
)
from .exporter import (
    export_to_excel,
    create_excel_bytes,
    export_to_csv,
)
from .browser import (
    make_browser_sync,
    make_browser_async,
    random_user_agent,
)
from .category import detect_category, CATEGORY_PATTERNS

__all__ = [
    # constants
    "USER_AGENTS", "DEFAULT_CONCURRENCY", "DEFAULT_MAX_PAGES", "DEFAULT_MAX_PRODUCTS",
    "AMAZON_JP_BASE", "SELLER_PROFILE_URL",
    # models
    "SellerInfo",
    # storage
    "atomic_write_json", "load_json", "SafeCache", "SafeProgress", "AsyncSafeCache",
    # parser
    "parse_seller_text", "SELLER_INFO_JS", "FULL_TEXT_JS",
    "parse_seller_profile_sync", "parse_seller_profile_async",
    # scraper
    "search_sellers_sync", "search_sellers_async",
    "extract_seller_ids_sync", "extract_seller_ids_async",
    # exporter
    "export_to_excel", "create_excel_bytes", "export_to_csv",
    # browser
    "make_browser_sync", "make_browser_async", "random_user_agent",
    # category
    "detect_category", "CATEGORY_PATTERNS",
]
