"""
Unit tests for crawler.category — product category detection.
"""

import pytest

from crawler.category import detect_category


class TestDetectCategory:
    def test_curling_iron(self):
        text = "カールヘアアイロン 2Way コードレス 巻き髪"
        assert detect_category(text) == "卷发棒/卷发器"

    def test_straight_iron(self):
        text = "ストレートアイロン ヘアストレート 縮毛矯正"
        assert detect_category(text) == "直发器/直发棒"

    def test_hair_dryer(self):
        text = "ドライヤー ヘアドライヤー マイナスイオン"
        assert detect_category(text) == "电吹风/吹风机"

    def test_beauty_device(self):
        text = "美顔器 フェイシャル LED マスク 美容 デバイス"
        assert detect_category(text) == "美容仪"

    def test_massage_gun(self):
        text = "マッサージガン 筋膜 massage gun"
        assert detect_category(text) == "筋膜枪/按摩器"

    def test_default_category(self):
        """No matching patterns should return default '美发用品'."""
        text = "ランダムな商品タイトル 特にカテゴリに関連しない"
        assert detect_category(text) == "美发用品"

    def test_empty_text(self):
        assert detect_category("") == "美发用品"

    def test_mixed_categories_picks_highest_score(self):
        """When multiple categories match, should pick the one with most hits."""
        text = "ドライヤー ドライヤー ドライヤー マッサージガン"
        assert detect_category(text) == "电吹风/吹风机"

    def test_case_insensitive_english(self):
        text = "hair dryer CURLING IRON straight"
        # Both curl and dryer match, but curl has 1 hit and dryer has 1 hit
        # First match wins in case of tie (dict ordering)
        result = detect_category(text)
        assert result in ("电吹风/吹风机", "卷发棒/卷发器")
