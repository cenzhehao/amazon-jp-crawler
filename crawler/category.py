"""Product category detection from seller's listed item titles."""

from __future__ import annotations

import re

from .constants import CATEGORY_PATTERNS


def detect_category(titles_text: str) -> str:
    """
    Detect product category from seller's listed item titles.

    Args:
        titles_text: concatenated product titles from seller's storefront

    Returns:
        Category label in Chinese (e.g. "卷发棒/卷发器").
        Defaults to "美发用品" if no pattern matches.
    """
    text = titles_text.lower()
    scores: dict[str, int] = {}

    for keywords, category in CATEGORY_PATTERNS:
        score = 0
        for kw in keywords:
            score += len(re.findall(kw, text, re.IGNORECASE))
        if score > 0:
            scores[category] = score

    if not scores:
        return "美发用品"

    best = max(scores, key=scores.get)
    return best
