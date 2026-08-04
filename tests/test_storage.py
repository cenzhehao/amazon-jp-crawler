"""
Unit tests for crawler.storage — atomic writes, SafeCache, SafeProgress.

These tests verify the P0 fixes:
  - P0-1: Concurrent cache race condition (SafeCache threading.Lock)
  - P0-2: Non-atomic progress writes (atomic_write_json temp+rename)
"""

import json
import os
import threading
from pathlib import Path

import pytest

from crawler.storage import (
    atomic_write_json,
    load_json,
    SafeCache,
    SafeProgress,
    AsyncSafeCache,
)


# ── atomic_write_json ──

class TestAtomicWriteJson:
    def test_write_and_read(self, tmp_path):
        """Basic write + read round-trip."""
        path = tmp_path / "test.json"
        data = {"key": "value", "number": 42}
        atomic_write_json(path, data)
        assert load_json(path) == data

    def test_creates_parent_dirs(self, tmp_path):
        """Should create parent directories if they don't exist."""
        path = tmp_path / "deep" / "nested" / "dir" / "test.json"
        atomic_write_json(path, {"a": 1})
        assert load_json(path) == {"a": 1}

    def test_overwrites_existing(self, tmp_path):
        """Overwriting should replace content atomically."""
        path = tmp_path / "test.json"
        atomic_write_json(path, {"version": 1})
        atomic_write_json(path, {"version": 2})
        assert load_json(path) == {"version": 2}

    def test_no_temp_file_left(self, tmp_path):
        """No .tmp files should remain after successful write."""
        path = tmp_path / "test.json"
        atomic_write_json(path, {"a": 1})
        temp_files = list(tmp_path.glob("*.tmp"))
        assert len(temp_files) == 0, f"Temp files left behind: {temp_files}"

    def test_unicode_preserved(self, tmp_path):
        """Japanese/Chinese characters should be preserved (ensure_ascii=False)."""
        path = tmp_path / "test.json"
        data = {"store": "東京店舗", "phone": "+86-138-0000-0000"}
        atomic_write_json(path, data)
        assert load_json(path) == data


# ── load_json ──

class TestLoadJson:
    def test_missing_file_returns_default(self, tmp_path):
        assert load_json(tmp_path / "nonexistent.json", default={"x": 1}) == {"x": 1}

    def test_corrupted_json_returns_default(self, tmp_path):
        """If JSON is corrupted (e.g. crash mid-write), should return default."""
        path = tmp_path / "corrupt.json"
        path.write_text("{broken json", encoding="utf-8")
        assert load_json(path, default={}) == {}

    def test_none_default(self, tmp_path):
        assert load_json(tmp_path / "nonexistent.json") is None


# ── SafeCache ──

class TestSafeCache:
    def test_get_missing_returns_none(self, tmp_path):
        cache = SafeCache(tmp_path / "cache.json")
        assert cache.get("NONEXIST") is None

    def test_put_and_get(self, tmp_path):
        cache = SafeCache(tmp_path / "cache.json")
        cache.put("A123", {"hit": True, "data": {"store": "test"}})
        assert cache.get("A123") == {"hit": True, "data": {"store": "test"}}

    def test_persistence(self, tmp_path):
        """Data should persist across SafeCache instances."""
        path = tmp_path / "cache.json"
        cache1 = SafeCache(path)
        cache1.put("A123", {"hit": True})

        cache2 = SafeCache(path)
        assert cache2.get("A123") == {"hit": True}

    def test_contains(self, tmp_path):
        cache = SafeCache(tmp_path / "cache.json")
        cache.put("A123", {"hit": True})
        assert "A123" in cache
        assert "B456" not in cache

    def test_len(self, tmp_path):
        cache = SafeCache(tmp_path / "cache.json")
        cache.put("A1", {"hit": True})
        cache.put("A2", {"hit": False})
        assert len(cache) == 2

    def test_concurrent_writes_no_data_loss(self, tmp_path):
        """
        P0-1 fix: multiple threads writing concurrently should not lose data.

        Without the threading.Lock, this test would fail due to
        read-modify-write race conditions.
        """
        path = tmp_path / "cache.json"
        cache = SafeCache(path)

        num_threads = 10
        writes_per_thread = 50

        def writer(thread_id: int):
            for i in range(writes_per_thread):
                seller_id = f"T{thread_id}_S{i}"
                cache.put(seller_id, {"hit": True, "thread": thread_id})

        threads = [threading.Thread(target=writer, args=(t,)) for t in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Every write should be present — no data loss
        assert len(cache) == num_threads * writes_per_thread

        # Verify a few random entries
        assert cache.get("T0_S0") == {"hit": True, "thread": 0}
        assert cache.get("T9_S49") == {"hit": True, "thread": 9}

        # Verify persistence
        cache2 = SafeCache(path)
        assert len(cache2) == num_threads * writes_per_thread


# ── SafeProgress ──

class TestSafeProgress:
    def test_default_state(self, tmp_path):
        progress = SafeProgress(tmp_path / "progress.json")
        assert progress.results == []
        assert progress.done_keywords == set()
        assert progress.processed_sellers == set()

    def test_add_result(self, tmp_path):
        progress = SafeProgress(tmp_path / "progress.json")
        progress.add_result({"seller_id": "A1", "store_name": "Test"})
        assert len(progress.results) == 1
        assert progress.results[0]["seller_id"] == "A1"

    def test_mark_keyword_done(self, tmp_path):
        progress = SafeProgress(tmp_path / "progress.json")
        progress.mark_keyword_done("直发器")
        progress.mark_keyword_done("直发器")  # duplicate should be ignored
        assert progress.done_keywords == {"直发器"}

    def test_add_processed(self, tmp_path):
        progress = SafeProgress(tmp_path / "progress.json")
        progress.add_processed("A1")
        progress.add_processed("A1")  # duplicate
        progress.add_processed("A2")
        assert progress.processed_sellers == {"A1", "A2"}

    def test_save_and_reload(self, tmp_path):
        """Progress should survive a crash (atomic save)."""
        path = tmp_path / "progress.json"
        progress = SafeProgress(path)
        progress.add_result({"seller_id": "A1", "store": "Test"})
        progress.mark_keyword_done("直发器")
        progress.add_processed("A1")
        progress.save()

        # Reload
        progress2 = SafeProgress(path)
        assert len(progress2.results) == 1
        assert progress2.done_keywords == {"直发器"}
        assert progress2.processed_sellers == {"A1"}

    def test_corrupted_progress_recovers(self, tmp_path):
        """If progress file is corrupted, should start fresh with defaults."""
        path = tmp_path / "progress.json"
        path.write_text("CORRUPTED{", encoding="utf-8")

        progress = SafeProgress(path)
        assert progress.results == []
        assert progress.done_keywords == set()


# ── AsyncSafeCache ──

class TestAsyncSafeCache:
    def test_basic_operations(self, tmp_path):
        cache = AsyncSafeCache(tmp_path / "cache.json")
        cache.put("A1", {"hit": True})
        assert cache.get("A1") == {"hit": True}
        assert "A1" in cache
        assert len(cache) == 1

    def test_flush_persists(self, tmp_path):
        path = tmp_path / "cache.json"
        cache = AsyncSafeCache(path)
        cache.put("A1", {"hit": True})
        cache.flush()

        # New instance should see persisted data
        cache2 = AsyncSafeCache(path)
        assert cache2.get("A1") == {"hit": True}

    def test_no_flush_no_persist(self, tmp_path):
        """Without flush, data stays in memory only."""
        path = tmp_path / "cache.json"
        cache = AsyncSafeCache(path)
        cache.put("A1", {"hit": True})
        # Don't flush

        cache2 = AsyncSafeCache(path)
        assert cache2.get("A1") is None
