"""
Unit tests for crawler.parser — seller profile text parsing.

These tests use sample text (no browser needed) to verify the regex
extraction logic that all crawler scripts share.
"""

import pytest

from crawler.parser import parse_seller_text
from crawler.models import SellerInfo


# ── Sample seller profile texts ──

SAMPLE_FULL_PROFILE = """
特定商取引法に基づく表記
販売業者: 株式会社テスト商事
住所: 〒100-0001 東京都千代田区千代田1-1-1 テストビル3F
運営責任者名: 山田太郎
店舗名: テスト商店
電話番号: +86-138-0000-0000
配送料について
"""

SAMPLE_NO_PHONE_FIELD = """
特定商取引法に基づく表記
販売業者: 深圳科技有限公司
住所: 中国広東省深圳市福田区華強北路1号
運営責任者名: 李明
店舗名: 深圳電子商店
連絡先: +86-139-8765-4321
配送料について
"""

SAMPLE_WITH_TEL_LABEL = """
販売業者: テスト会社
店舗名: テスト店
住所: 東京都港区六本木1-2-3
TEL: +86 139 1234 5678
運営責任者名: 佐藤花子
"""

SAMPLE_JAPANESE_PHONE = """
販売業者: 日本株式会社
店舗名: 日本ショップ
住所: 大阪府大阪市中央区1-1-1
電話番号: 03-1234-5678
運営責任者名: 田中次郎
"""

SAMPLE_EMPTY = ""

SAMPLE_GARBLED = "asdfghjk1234567890"


# ── Tests ──

class TestParseSellerText:
    def test_full_profile(self):
        """All fields should be extracted from a complete profile."""
        info = parse_seller_text(SAMPLE_FULL_PROFILE, seller_id="A123", keyword="直发器")
        assert info is not None
        assert info.store_name == "テスト商店"
        assert info.company == "株式会社テスト商事"
        assert info.person == "山田太郎"
        assert "+86" in info.phone
        assert "東京都" in info.address
        assert info.seller_id == "A123"
        assert info.keyword == "直发器"
        assert info.is_plus86 is True

    def test_plus86_fallback(self):
        """If 電話番号 field is missing, should find +86 in text."""
        info = parse_seller_text(SAMPLE_NO_PHONE_FIELD, seller_id="B456")
        assert info is not None
        assert info.company == "深圳科技有限公司"
        assert info.store_name == "深圳電子商店"
        assert info.is_plus86 is True

    def test_tel_label(self):
        """Should match TEL: label as alternative to 電話番号."""
        info = parse_seller_text(SAMPLE_WITH_TEL_LABEL, seller_id="C789")
        assert info is not None
        assert "+86" in info.phone
        assert info.is_plus86 is True

    def test_japanese_phone_not_plus86(self):
        """Japanese phone numbers should not be flagged as +86."""
        info = parse_seller_text(SAMPLE_JAPANESE_PHONE, seller_id="D012")
        assert info is not None
        assert info.is_plus86 is False
        assert "03-1234" in info.phone

    def test_empty_text_returns_none(self):
        """Empty input should return None."""
        assert parse_seller_text(SAMPLE_EMPTY) is None

    def test_garbled_text_returns_none(self):
        """Text without any recognizable labels should return None."""
        assert parse_seller_text(SAMPLE_GARBLED) is None

    def test_no_seller_id(self):
        """Should work without seller_id (source_url stays empty)."""
        info = parse_seller_text(SAMPLE_FULL_PROFILE)
        assert info is not None
        assert info.source_url == ""

    def test_address_multiline(self):
        """Address should be collapsed to a single line."""
        text = """
        販売業者: テスト会社
        住所: 〒100-0001
        東京都千代田区
        千代田1-1-1
        テストビル3F
        運営責任者名: 山田
        """
        info = parse_seller_text(text)
        assert info is not None
        assert "\n" not in info.address
        assert "東京都" in info.address

    def test_source_url_generated(self):
        """source_url should be generated from seller_id."""
        info = parse_seller_text(SAMPLE_FULL_PROFILE, seller_id="TEST123")
        assert info is not None
        assert "seller=TEST123" in info.source_url


class TestSellerInfo:
    def test_is_plus86_true(self):
        info = SellerInfo(store_name="Test", phone="+86-138-0000-0000")
        assert info.is_plus86 is True

    def test_is_plus86_false(self):
        info = SellerInfo(store_name="Test", phone="03-1234-5678")
        assert info.is_plus86 is False

    def test_is_plus86_empty(self):
        info = SellerInfo(store_name="Test", phone="")
        assert info.is_plus86 is False

    def test_bool_truthy_with_store(self):
        info = SellerInfo(store_name="Test")
        assert bool(info) is True

    def test_bool_truthy_with_company(self):
        info = SellerInfo(company="Test Corp")
        assert bool(info) is True

    def test_bool_falsy_empty(self):
        info = SellerInfo()
        assert bool(info) is False

    def test_to_dict_roundtrip(self):
        info = SellerInfo(
            store_name="Store", company="Corp", phone="+86-138",
            seller_id="A1", keyword="直发器",
        )
        d = info.to_dict()
        info2 = SellerInfo.from_dict(d)
        assert info2.store_name == "Store"
        assert info2.seller_id == "A1"
        assert info2.keyword == "直发器"

    def test_from_dict_tolerates_extra_keys(self):
        """from_dict should ignore unknown keys gracefully."""
        d = {"store_name": "Test", "unknown_key": "ignored", "extra": 123}
        info = SellerInfo.from_dict(d)
        assert info.store_name == "Test"
