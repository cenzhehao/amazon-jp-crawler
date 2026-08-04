"""
Atomic file I/O and thread-safe cache/progress storage.

Fixes P0 issues:
  - P0-1: Concurrent cache race condition (SafeCache uses threading.Lock)
  - P0-2: Non-atomic progress writes (atomic_write_json uses temp-file + rename)
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Optional


# ──────────────────────────────────────────────
#  Low-level atomic JSON I/O
# ──────────────────────────────────────────────

def atomic_write_json(path: Path | str, data: Any) -> None:
    """
    Atomically write *data* as JSON to *path*.

    Strategy: write to a temp file in the same directory, then os.replace()
    (atomic on both Windows and POSIX). If the process crashes mid-write,
    the original file is left intact.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, str(path))
    except BaseException:
        # Clean up the temp file on any failure
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def load_json(path: Path | str, default: Any = None) -> Any:
    """
    Load JSON from *path*. Returns *default* if the file does not exist
    or contains invalid JSON (corruption recovery).
    """
    path = Path(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


# ──────────────────────────────────────────────
#  SafeCache — thread-safe seller cache
# ──────────────────────────────────────────────

class SafeCache:
    """
    Thread-safe seller cache with atomic persistence.

    Multiple threads (or async workers via run_in_executor) can call
    get/put concurrently. All writes are atomic — a crash never corrupts
    the cache file.

    Usage (sync):
        cache = SafeCache(Path("results/seller_cache.json"))
        cached = cache.get("A123")
        if cached is None:
            ... crawl ...
            cache.put("A123", {"hit": True, "data": {...}})
    """

    def __init__(self, path: Path | str):
        self._path = Path(path)
        self._lock = threading.Lock()
        self._data: dict = load_json(self._path, default={})

    def get(self, seller_id: str) -> Optional[dict]:
        """Return cached entry for *seller_id*, or None."""
        with self._lock:
            return self._data.get(seller_id)

    def put(self, seller_id: str, value: dict) -> None:
        """Update cache entry and persist atomically."""
        with self._lock:
            self._data[seller_id] = value
            atomic_write_json(self._path, self._data)

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._data

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def snapshot(self) -> dict:
        """Return a shallow copy of the entire cache."""
        with self._lock:
            return dict(self._data)

    def flush(self) -> None:
        """Force-write current data to disk (no-op if already persisted)."""
        with self._lock:
            atomic_write_json(self._path, self._data)


# ──────────────────────────────────────────────
#  AsyncSafeCache — async-friendly cache (no locks needed)
# ──────────────────────────────────────────────

class AsyncSafeCache:
    """
    Async-friendly seller cache.

    Since Python's asyncio runs on a single thread, in-memory dict access
    is inherently safe — no Lock needed. We batch disk writes and flush
    periodically to avoid I/O on every seller.

    Usage (async):
        cache = AsyncSafeCache(Path("results/seller_cache.json"))
        cached = cache.get("A123")
        if cached is None:
            ... crawl ...
            cache.put("A123", {"hit": True, "data": {...}})
        cache.flush()  # call after each keyword or every N sellers
    """

    def __init__(self, path: Path | str):
        self._path = Path(path)
        self._data: dict = load_json(self._path, default={})
        self._dirty = False

    def get(self, seller_id: str) -> Optional[dict]:
        return self._data.get(seller_id)

    def put(self, seller_id: str, value: dict) -> None:
        self._data[seller_id] = value
        self._dirty = True

    def __contains__(self, key: str) -> bool:
        return key in self._data

    def __len__(self) -> int:
        return len(self._data)

    def snapshot(self) -> dict:
        return dict(self._data)

    def flush(self) -> None:
        """Persist to disk if there are unsaved changes."""
        if self._dirty:
            atomic_write_json(self._path, self._data)
            self._dirty = False


# ──────────────────────────────────────────────
#  SafeProgress — thread-safe progress tracker
# ──────────────────────────────────────────────

class SafeProgress:
    """
    Thread-safe progress tracker with atomic persistence.

    Tracks: processed_sellers, results, done_keywords.
    All writes are atomic — a crash mid-crawl never corrupts progress.

    Usage:
        progress = SafeProgress(Path("results/progress.json"))
        progress.add_processed("A123")
        progress.add_result({...})
        progress.mark_keyword_done("直发器")
        progress.save()  # persist to disk
    """

    def __init__(self, path: Path | str):
        self._path = Path(path)
        self._lock = threading.Lock()
        self._data: dict = load_json(self._path, default={
            "processed_sellers": [],
            "results": [],
            "done_keywords": [],
        })
        # Ensure all keys exist
        for key in ("processed_sellers", "results", "done_keywords"):
            if key not in self._data:
                self._data[key] = []

    def add_result(self, result: dict) -> None:
        with self._lock:
            self._data["results"].append(result)

    def set_results(self, results: list[dict]) -> None:
        with self._lock:
            self._data["results"] = results

    def add_processed(self, seller_id: str) -> None:
        with self._lock:
            if seller_id not in self._data["processed_sellers"]:
                self._data["processed_sellers"].append(seller_id)

    def mark_keyword_done(self, keyword: str) -> None:
        with self._lock:
            if keyword not in self._data["done_keywords"]:
                self._data["done_keywords"].append(keyword)

    def save(self) -> None:
        """Atomically persist current state to disk."""
        with self._lock:
            atomic_write_json(self._path, self._data)

    @property
    def results(self) -> list[dict]:
        with self._lock:
            return list(self._data["results"])

    @property
    def done_keywords(self) -> set[str]:
        with self._lock:
            return set(self._data["done_keywords"])

    @property
    def processed_sellers(self) -> set[str]:
        with self._lock:
            return set(self._data["processed_sellers"])

    @property
    def result_count(self) -> int:
        with self._lock:
            return len(self._data["results"])
