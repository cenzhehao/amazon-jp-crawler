"""Data models for seller information."""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from typing import Optional


@dataclass
class SellerInfo:
    """Parsed seller profile data from Amazon Japan."""
    store_name: str = ""       # 店舗名
    company: str = ""          # 販売業者
    person: str = ""           # 運営責任者名
    phone: str = ""            # 電話番号
    address: str = ""          # 住所
    seller_id: str = ""
    source_url: str = ""
    keyword: str = ""          # search keyword / product category

    def to_dict(self) -> dict:
        """Serialize to dictionary (for JSON storage / progress files)."""
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> SellerInfo:
        """Deserialize from dictionary. Tolerates extra/missing keys."""
        known = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in d.items() if k in known}
        return cls(**filtered)

    @property
    def is_plus86(self) -> bool:
        """True if phone number starts with +86 (Chinese mainland)."""
        return "+86" in self.phone

    def __bool__(self) -> bool:
        """A SellerInfo is 'truthy' if it has at least a store name or company."""
        return bool(self.store_name or self.company)
