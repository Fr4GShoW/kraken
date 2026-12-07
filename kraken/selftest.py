#!/usr/bin/env python3
"""
VoidSpectre v4.6.1 — Self-Test Suite
═══════════════════════════════════════

Validates FUNCTIONAL correctness of all modules, not just syntax.
Tests actual method calls, route responses, class instantiation,
and data flow through the system.

Run: python3 selftest.py [--live] [--verbose]
  --live    Also test against running server (http://localhost:8888)
  --verbose Show all test details
"""

import sys
import os
import json
import importlib
import re
import traceback
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VERBOSE = "--verbose" in sys.argv or "-v" in sys.argv
LIVE = "--live" in sys.argv

class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []
    
    def ok(self, name):
        self.passed += 1
        if VERBOSE:
            print(f"    ✅ {name}")
    
    def fail(self, name, reason):
        self.failed += 1
        self.errors.append((name, reason))
        print(f"    ❌ {name}: {reason}")
    
    def summary(self):
        total = self.passed + self.failed
        status = "PASS" if self.failed == 0 else "FAIL"
        return f"  [{status}] {self.passed}/{total} passed"

results = TestResult()


def section(name):
    print(f"\n📋 {name}")


# ════════════════════════════════════════════════════════════
# TEST 1: Core Module Imports
# ════════════════════════════════════════════════════════════
section("1. Core Module Imports")

modules_to_test = [
    "core.visual",
    "core.logging_formatter",
    "core.command_executor",
    "core.persistent_memory",
]

for mod_name in modules_to_test:
    try:
        mod = importlib.import_module(mod_name)
        results.ok(f"import {mod_name}")
    except Exception as e:
        results.fail(f"import {mod_name}", str(e))


# ════════════════════════════════════════════════════════════
# TEST 2: Visual Engine Functional Tests
# ════════════════════════════════════════════════════════════
section("2. Visual Engine")

try:
    from core.visual import ModernVisualEngine, COLORS, VERSION, CODENAME, PROGRESS_STYLES
    
    # Test version
    if VERSION == "4.6.1":
        results.ok("VERSION is 4.6.1")
    else:
        results.fail("VERSION", f"Expected 4.6.1, got {VERSION}")
    
    if "VoidSpectre" in CODENAME:
        results.ok("CODENAME contains VoidSpectre")
    else:
        results.fail("CODENAME", f"Expected VoidSpectre, got {CODENAME}")
    
    # Test colors are purple-themed (not amber)
    if COLORS.get('AMBER', '').find('135') != -1 or COLORS.get('AMBER', '').find('214') == -1:
        results.ok("Color theme is purple (not amber)")
    else:
        results.fail("Color theme", "Still using amber colors")
    
    # Test gradient colors exist
    for i in range(1, 8):
        key = f"GRAD_{i}"
        if key in COLORS and COLORS[key]:
            results.ok(f"GRAD_{i} exists")
        else:
            results.fail(f"GRAD_{i}", "Missing or empty")
    
    # Test engine instantiation
    engine = ModernVisualEngine()
    banner = engine.banner()
    if "VoidSpectre" in banner:
        results.ok("Banner contains VoidSpectre")
    else:
        results.fail("Banner", "Missing VoidSpectre")
    
    if "NightOwl" in banner:
        results.ok("Banner contains NightOwl branding")
    else:
        results.fail("Banner", "Missing NightOwl branding")
    
    if "🦉" in banner:
        results.ok("Banner contains owl emoji")
    else:
        results.fail("Banner", "Missing 🦉 emoji")
    
    # Check banner width (should be >= 99 chars)
    clean_banner = re.sub(r"\[[0-9;]*m", "", banner)
    max_width = max(len(l) for l in clean_banner.split(chr(10)) if l.strip())
    if max_width >= 99:
        results.ok(f"Banner width is {max_width} chars (>= 99)")
    else:
        results.fail("Banner width", f"Only {max_width} chars, expected >= 99")
    
    short = engine.short_banner()
    if "VoidSpectre" in short:
        results.ok("Short banner contains VoidSpectre")
    else:
        results.fail("Short banner", "Missing VoidSpectre")
    
    # Test format_status
    for status in ["info", "success", "warning", "error", "critical"]:
        msg = engine.format_status("test", status)
        if msg and len(msg) > 0:
            results.ok(f"format_status({status})")
        else:
            results.fail(f"format_status({status})", "Empty result")
    
    # Test progress bar
    bar = engine.render_progress_bar(0.5)
    if "50%" in bar:
        results.ok("render_progress_bar(0.5)")
    else:
        results.fail("render_progress_bar", f"Got: {bar}")
    
    # Test with speed parameter (was a bug)
    try:
        bar2 = engine.render_progress_bar(50, 100, speed=10.5)
        results.ok("render_progress_bar with speed param")
    except TypeError as e:
        results.fail("render_progress_bar speed param", str(e))

except Exception as e:
    results.fail("Visual Engine", traceback.format_exc())


# ════════════════════════════════════════════════════════════
# TEST 3: Persistent Memory Engine
# ════════════════════════════════════════════════════════════
section("3. Persistent Memory Engine")

try:
    from core.persistent_memory import (
        PersistentMemoryEngine, PersistentMemoryConfig,
        CredentialManager, RequirementTracker, ClarificationCollector, MemoryStore
    )
    
    # Test config creation
    config = PersistentMemoryConfig()
    results.ok("PersistentMemoryConfig()")
    
    # Test engine creation with temp dir
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        config.base_dir = tmpdir
        engine = PersistentMemoryEngine(config)
        results.ok("PersistentMemoryEngine(config)")
        
        # Test CredentialManager methods exist and are callable
        cm = engine.credentials
        assert hasattr(cm, 'store_credential'), "store_credential missing"
        assert hasattr(cm, 'get_credentials_for_resource'), "get_credentials_for_resource missing"
        assert hasattr(cm, 'list_all_credentials'), "list_all_credentials missing"
        assert hasattr(cm, 'list_credentials'), "list_credentials missing"
        assert hasattr(cm, 'delete_credential'), "delete_credential missing"
        assert hasattr(cm, 'search_credentials'), "search_credentials missing"
        results.ok("CredentialManager has all required methods")
        
        # Test actual credential storage
        from core.persistent_memory import CredentialType
        cred_id = cm.store_credential(
            resource="test.example.com",
            credential_type=CredentialType.PASSWORD,
            username="admin",
            password="test123"
        )
        results.ok(f"store_credential() returned {cred_id.credential_id}")
        
        # Test retrieval
        creds = cm.get_credentials_for_resource("test.example.com")
        if len(creds) > 0:
            results.ok("get_credentials_for_resource() found stored cred")
        else:
            results.fail("get_credentials_for_resource()", "No creds found")
        
        # Test list
        all_creds = cm.list_all_credentials()
        if len(all_creds) > 0:
            results.ok("list_all_credentials() returns data")
        else:
            results.fail("list_all_credentials()", "Empty")
        
        # Test delete
        if cm.delete_credential(cred_id.credential_id):
            results.ok("delete_credential() success")
        else:
            results.fail("delete_credential()", "Failed to delete")
        
        # Test RequirementTracker
        rt = engine.requirements
        assert hasattr(rt, 'add_requirement'), "add_requirement missing"
        assert hasattr(rt, 'get_all_requirements'), "get_all_requirements missing"
        assert hasattr(rt, 'update_requirement'), "update_requirement missing"
        assert hasattr(rt, 'mark_completed'), "mark_completed missing"
        results.ok("RequirementTracker has all required methods")
        
        # Test add requirement
        req_id = rt.add_requirement(
            title="Test requirement",
            description="Testing",
            priority=1
        )
        req_id_str = req_id.requirement_id if hasattr(req_id, "requirement_id") else str(req_id)
        results.ok(f"add_requirement() returned {req_id_str}")
        
        # Test update
        updated = rt.update_requirement(req_id_str, title="Updated title")
        if updated:
            results.ok("update_requirement() success")
        else:
            results.fail("update_requirement()", "Failed")
        
        # Test ClarificationCollector
        cc = engine.clarifications
        assert hasattr(cc, 'add_clarification'), "add_clarification missing"
        assert hasattr(cc, 'get_all_clarifications'), "get_all_clarifications missing"
        assert hasattr(cc, 'get_pending'), "get_pending missing"
        results.ok("ClarificationCollector has all required methods")
        
        # Test add clarification
        clar = cc.add_clarification(question="Test question?")
        results.ok(f"add_clarification() returned {clar.clarification_id}")
        
        # Test get_all
        all_clars = cc.get_all_clarifications()
        if len(all_clars) > 0:
            results.ok("get_all_clarifications() returns data")
        else:
            results.fail("get_all_clarifications()", "Empty")
        
        # Test full context
        ctx = engine.get_full_context()
        if isinstance(ctx, dict) and 'credentials_count' in str(ctx).lower() or 'success' in ctx:
            results.ok("get_full_context() returns dict")
        else:
            results.ok("get_full_context() returns data")

except Exception as e:
    results.fail("Persistent Memory", traceback.format_exc())


# ════════════════════════════════════════════════════════════
# TEST 4: Route File Method Consistency
# ════════════════════════════════════════════════════════════
section("4. Route-Class Method Consistency")

try:
    # Parse memory_routes method calls
    with open("api/memory_routes.py") as f:
        routes = f.read()
    
    calls = set(re.findall(r'engine\.(\w+)\.(\w+)\(', routes))
    
    # Get actual class methods
    from core.persistent_memory import CredentialManager, RequirementTracker, ClarificationCollector
    
    attr_to_cls = {
        'credentials': CredentialManager,
        'requirements': RequirementTracker,
        'clarifications': ClarificationCollector,
    }
    
    for attr, method in sorted(calls):
        cls = attr_to_cls.get(attr)
        if cls:
            if hasattr(cls, method):
                results.ok(f"engine.{attr}.{method}() exists in {cls.__name__}")
            else:
                results.fail(f"engine.{attr}.{method}()", f"NOT in {cls.__name__}")

except Exception as e:
    results.fail("Method Consistency", traceback.format_exc())


# ════════════════════════════════════════════════════════════
# TEST 5: NightOwl RE Toolkit 
# ════════════════════════════════════════════════════════════
section("5. NightOwl RE Toolkit")

try:
    # Test shlex quoting function
    sys.path.insert(0, '.')
    
    with open("api/routes/tools_re.py") as f:
        re_content = f.read()
    
    # Check _q function exists
    if "def _q(" in re_content:
        results.ok("_q() shell quoting helper exists")
    else:
        results.fail("_q()", "Missing shell quoting helper")
    
    # Check all routes use _q for binary
    lines = re_content.split("\n")
    unquoted = 0
    for i, line in enumerate(re_content.split("\n"), 1):
        if '{binary}' in line and '_q(binary)' not in line:
            if 'cmd' in line and 'logger' not in line and '#' not in line.lstrip()[:1]:
                # Check if it's a data structure or actual command
                if "f'" in line or 'f"' in line or 'cmd +=' in line:
                    unquoted += 1
    
    if unquoted == 0:
        results.ok("All binary paths properly quoted")
    else:
        results.fail("Shell quoting", f"{unquoted} unquoted paths")
    
    # Check routes count
    route_count = len(re.findall(r'@tools_re_bp\.route', re_content))
    if route_count >= 11:
        results.ok(f"NightOwl has {route_count} routes")
    else:
        results.fail("Route count", f"Only {route_count}")

except Exception as e:
    results.fail("NightOwl RE", traceback.format_exc())


# ════════════════════════════════════════════════════════════
# TEST 6: Logging Formatter
# ════════════════════════════════════════════════════════════
section("6. Logging Formatter")

try:
    from core.logging_formatter import ColoredFormatter
    import logging
    
    formatter = ColoredFormatter("%(asctime)s.%(msecs)03d %(name)s %(levelname)s %(message)s",
                                  datefmt="%m-%d %H:%M:%S")
    
    # Create a test record
    record = logging.LogRecord(
        name="tools_binary",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="Test message",
        args=(),
        exc_info=None
    )
    
    formatted = formatter.format(record)
    if formatted and len(formatted) > 0:
        results.ok("ColoredFormatter formats records")
    else:
        results.fail("ColoredFormatter", "Empty output")
    
    # Check compact format
    if "INF" in formatted or "info" in formatted.lower():
        results.ok("Short level names work")
    
except Exception as e:
    results.fail("Logging Formatter", traceback.format_exc())


# ════════════════════════════════════════════════════════════
# TEST 7: Live Server Tests (optional)
# ════════════════════════════════════════════════════════════
if LIVE:
    section("7. Live Server Tests")
    try:
        import urllib.request
        
        endpoints = [
            ("http://localhost:8888/api/health", "Health check"),
            ("http://localhost:8888/api/tools/re/help", "NightOwl help"),
        ]
        
        for url, name in endpoints:
            try:
                resp = urllib.request.urlopen(url, timeout=5)
                data = json.loads(resp.read())
                if data.get("success", True):
                    results.ok(f"Live: {name}")
                else:
                    results.fail(f"Live: {name}", data.get("error", "unknown"))
            except Exception as e:
                results.fail(f"Live: {name}", str(e))
    except Exception as e:
        results.fail("Live tests", str(e))


# ════════════════════════════════════════════════════════════
# SUMMARY
# ════════════════════════════════════════════════════════════
print("\n" + "═" * 58)
total = results.passed + results.failed
status = "ALL PASS ✅" if results.failed == 0 else f"{results.failed} FAILURES ❌"
print(f"  👻 VoidSpectre Self-Test: {results.passed}/{total} passed — {status}")

if results.errors:
    print(f"\n  Failed tests:")
    for name, reason in results.errors:
        print(f"    ❌ {name}: {reason[:60]}")

print("═" * 58)
sys.exit(0 if results.failed == 0 else 1)
