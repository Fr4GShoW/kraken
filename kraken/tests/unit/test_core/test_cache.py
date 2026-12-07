"""
Unit tests for KrakenCache

Tests cover:
- Cache initialization
- Cache operations via CacheManager
- KrakenCache scan caching
- Statistics tracking

Target: 90%+ code coverage
"""

import pytest
import sys
import os
import time
from unittest.mock import patch

# Add parent directories to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.cache import KrakenCache, CacheManager, InMemoryCache


class TestInMemoryCache:
    """Test the in-memory cache backend"""

    def test_backend_initializes(self):
        """Test backend initializes correctly"""
        backend = InMemoryCache()
        assert backend.size() == 0

    def test_set_and_get(self):
        """Test basic set and get"""
        backend = InMemoryCache()
        backend.set("key1", "value1", ttl=300)
        result = backend.get("key1")
        assert result == "value1"

    def test_get_nonexistent_returns_none(self):
        """Test get on missing key returns None"""
        backend = InMemoryCache()
        assert backend.get("missing") is None

    def test_delete(self):
        """Test delete removes entry"""
        backend = InMemoryCache()
        backend.set("key1", "value1", ttl=300)
        assert backend.delete("key1") is True
        assert backend.get("key1") is None

    def test_exists(self):
        """Test exists check"""
        backend = InMemoryCache()
        backend.set("key1", "value1", ttl=300)
        assert backend.exists("key1") is True
        assert backend.exists("missing") is False

    def test_clear(self):
        """Test clear removes all entries"""
        backend = InMemoryCache()
        backend.set("k1", "v1", ttl=300)
        backend.set("k2", "v2", ttl=300)
        backend.clear()
        assert backend.size() == 0

    def test_size(self):
        """Test size tracking"""
        backend = InMemoryCache()
        backend.set("k1", "v1", ttl=300)
        backend.set("k2", "v2", ttl=300)
        assert backend.size() == 2

    def test_keys_all(self):
        """Test listing all keys"""
        backend = InMemoryCache()
        backend.set("test:a", "1", ttl=300)
        backend.set("test:b", "2", ttl=300)
        keys = backend.keys("*")
        assert len(keys) == 2

    def test_keys_pattern(self):
        """Test key pattern matching"""
        backend = InMemoryCache()
        backend.set("scan:a", "1", ttl=300)
        backend.set("scan:b", "2", ttl=300)
        backend.set("other:c", "3", ttl=300)
        keys = backend.keys("scan:*")
        assert len(keys) == 2


class TestCacheManager:
    """Test the CacheManager class"""

    def test_init_defaults(self):
        """Test CacheManager initializes with defaults"""
        cm = CacheManager(namespace="test")
        assert cm.namespace == "test"
        assert cm.default_ttl == 300

    def test_init_custom_ttl(self):
        """Test CacheManager with custom TTL"""
        cm = CacheManager(namespace="test", default_ttl=600)
        assert cm.default_ttl == 600

    def test_set_and_get(self):
        """Test basic set and get via CacheManager"""
        cm = CacheManager(namespace="unittest_sg")
        cm.set("mykey", {"data": "hello"})
        result = cm.get("mykey")
        assert result == {"data": "hello"}

    def test_get_nonexistent(self):
        """Test get returns None for missing key"""
        cm = CacheManager(namespace="unittest_gn")
        result = cm.get("nonexistent_key_xyz")
        assert result is None

    def test_delete(self):
        """Test delete removes key"""
        cm = CacheManager(namespace="unittest_del")
        cm.set("delme", "value")
        assert cm.delete("delme") is True
        assert cm.get("delme") is None

    def test_exists(self):
        """Test exists check"""
        cm = CacheManager(namespace="unittest_ex")
        cm.set("exists_key", "val")
        assert cm.exists("exists_key") is True
        assert cm.exists("no_key") is False

    def test_clear_namespace(self):
        """Test clearing namespace"""
        cm = CacheManager(namespace="unittest_clr")
        cm.set("a", "1")
        cm.set("b", "2")
        cm.clear_namespace()
        assert cm.get("a") is None
        assert cm.get("b") is None

    def test_status(self):
        """Test status returns proper dict"""
        cm = CacheManager(namespace="unittest_st")
        status = cm.status()
        assert isinstance(status, dict)
        assert "backend" in status
        assert "namespace" in status

    def test_set_with_custom_ttl(self):
        """Test set with custom TTL"""
        cm = CacheManager(namespace="unittest_ttl")
        cm.set("key", "value", ttl=60)
        assert cm.get("key") == "value"


class TestKrakenCache:
    """Test the KrakenCache scan-level cache"""

    def test_init(self):
        """Test KrakenCache initialization"""
        cache = KrakenCache(namespace="unittest_init")
        assert cache.ttl == 3600
        assert cache.cache is not None

    def test_init_custom_ttl(self):
        """Test KrakenCache with custom TTL"""
        cache = KrakenCache(namespace="unittest_ct", ttl=120)
        assert cache.ttl == 120

    def test_cache_result_and_get(self):
        """Test caching and retrieving scan results"""
        cache = KrakenCache(namespace="unittest_cr")
        result = {"findings": ["vuln1"], "status": "complete"}
        cache.cache_result("nmap", "10.0.0.1", result)
        retrieved = cache.get_cached_result("nmap", "10.0.0.1")
        assert retrieved is not None
        assert retrieved["findings"] == ["vuln1"]

    def test_get_uncached_returns_none(self):
        """Test get_cached_result returns None for uncached"""
        cache = KrakenCache(namespace="unittest_uc")
        result = cache.get_cached_result("nonexistent_tool", "no_target")
        assert result is None

    def test_cache_with_params(self):
        """Test caching with parameters"""
        cache = KrakenCache(namespace="unittest_par")
        params = {"ports": "80,443", "timing": "T4"}
        result = {"ports_open": [80, 443]}
        cache.cache_result("nmap", "10.0.0.1", result, params=params)
        retrieved = cache.get_cached_result("nmap", "10.0.0.1", params=params)
        assert retrieved is not None
        assert retrieved["ports_open"] == [80, 443]

    def test_different_params_different_cache(self):
        """Test that different params create different cache entries"""
        cache = KrakenCache(namespace="unittest_dp")
        cache.cache_result("nmap", "10.0.0.1", {"result": "A"}, params={"p": "80"})
        cache.cache_result("nmap", "10.0.0.1", {"result": "B"}, params={"p": "443"})
        r1 = cache.get_cached_result("nmap", "10.0.0.1", params={"p": "80"})
        r2 = cache.get_cached_result("nmap", "10.0.0.1", params={"p": "443"})
        assert r1["result"] == "A"
        assert r2["result"] == "B"

    def test_invalidate(self):
        """Test cache invalidation"""
        cache = KrakenCache(namespace="unittest_inv")
        cache.cache_result("nmap", "10.0.0.1", {"data": "test"})
        cache.invalidate("nmap", "10.0.0.1")
        assert cache.get_cached_result("nmap", "10.0.0.1") is None

    def test_status(self):
        """Test status returns dict"""
        cache = KrakenCache(namespace="unittest_stat")
        status = cache.status()
        assert isinstance(status, dict)
        assert "default_ttl" in status

    def test_cache_overwrites(self):
        """Test that caching same key overwrites"""
        cache = KrakenCache(namespace="unittest_ow")
        cache.cache_result("nmap", "target", {"version": 1})
        cache.cache_result("nmap", "target", {"version": 2})
        result = cache.get_cached_result("nmap", "target")
        assert result["version"] == 2

    def test_different_tools_separate(self):
        """Test different tools cached separately"""
        cache = KrakenCache(namespace="unittest_ts")
        cache.cache_result("nmap", "target", {"tool": "nmap"})
        cache.cache_result("nuclei", "target", {"tool": "nuclei"})
        r1 = cache.get_cached_result("nmap", "target")
        r2 = cache.get_cached_result("nuclei", "target")
        assert r1["tool"] == "nmap"
        assert r2["tool"] == "nuclei"


class TestCacheIntegration:
    """Integration tests for cache system"""

    def test_realistic_scan_workflow(self):
        """Test cache with realistic scanning workflow"""
        cache = KrakenCache(namespace="unittest_rw", ttl=3600)
        targets = ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
        tools = ["nmap", "nuclei", "nikto"]

        for target in targets:
            for tool in tools:
                result = {"tool": tool, "target": target, "findings": []}
                # First access - miss
                assert cache.get_cached_result(tool, target) is None
                # Cache it
                cache.cache_result(tool, target, result)
                # Second access - hit
                cached = cache.get_cached_result(tool, target)
                assert cached == result

    def test_cache_handles_complex_results(self):
        """Test cache with complex nested results"""
        cache = KrakenCache(namespace="unittest_cx")
        complex_result = {
            "tool": "nmap",
            "hosts": [
                {"ip": "10.0.0.1", "ports": [{"port": 80, "service": "http"}]},
                {"ip": "10.0.0.2", "ports": [{"port": 22, "service": "ssh"}]},
            ],
            "metadata": {"scan_time": 12.5, "args": "-sV -sC"},
        }
        cache.cache_result("nmap", "10.0.0.0/24", complex_result)
        retrieved = cache.get_cached_result("nmap", "10.0.0.0/24")
        assert retrieved == complex_result
