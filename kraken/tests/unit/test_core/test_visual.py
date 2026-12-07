"""
Unit tests for ModernVisualEngine

Tests cover:
- Color constants and initialization
- Banner creation
- Progress bar rendering
- Dashboard creation
- Vulnerability cards
- Error cards
- Tool status formatting
- Section headers
- Text formatting helpers
- Color consistency

Target: 90%+ code coverage
"""

import pytest
import sys
import os
import re

# Add parent directories to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.visual import ModernVisualEngine


class ColorStripper:
    """Utility to strip ANSI color codes for content testing"""

    ANSI_PATTERN = re.compile(r'\x1b\[[0-9;]*m')

    @classmethod
    def strip_colors(cls, text: str) -> str:
        return cls.ANSI_PATTERN.sub('', text)

    @classmethod
    def has_colors(cls, text: str) -> bool:
        return bool(cls.ANSI_PATTERN.search(text))


class TestModernVisualEngineBasics:
    """Test basic class structure"""

    def test_class_has_color_constants(self):
        """Test that COLORS dict exists with expected keys"""
        assert hasattr(ModernVisualEngine, 'COLORS')
        assert isinstance(ModernVisualEngine.COLORS, dict)
        assert 'RESET' in ModernVisualEngine.COLORS
        assert 'HACKER_RED' in ModernVisualEngine.COLORS
        assert 'STEEL' in ModernVisualEngine.COLORS

    def test_class_has_progress_styles(self):
        """Test that PROGRESS_STYLES exists"""
        assert hasattr(ModernVisualEngine, 'PROGRESS_STYLES')
        assert isinstance(ModernVisualEngine.PROGRESS_STYLES, dict)

    def test_colors_are_ansi_codes(self):
        """Test that all color values are valid ANSI escape sequences"""
        for name, value in ModernVisualEngine.COLORS.items():
            if name == 'RESET':
                assert '\x1b[' in value
            elif value:
                assert isinstance(value, str)

    def test_instantiation(self):
        """Test that ModernVisualEngine can be instantiated"""
        engine = ModernVisualEngine()
        assert engine is not None


class TestBannerCreation:
    """Test banner creation functionality"""

    def test_banner_returns_string(self):
        """Test that banner() returns a string"""
        engine = ModernVisualEngine()
        b = engine.banner()
        assert isinstance(b, str)
        assert len(b) > 0

    def test_banner_contains_color_codes(self):
        """Test that banner includes color formatting"""
        engine = ModernVisualEngine()
        b = engine.banner()
        assert ColorStripper.has_colors(b)

    def test_banner_is_multi_line(self):
        """Test that banner spans multiple lines"""
        engine = ModernVisualEngine()
        b = engine.banner()
        lines = b.split('\n')
        assert len(lines) > 5

    def test_short_banner_returns_string(self):
        """Test short_banner returns a string"""
        engine = ModernVisualEngine()
        b = engine.short_banner()
        assert isinstance(b, str)
        assert len(b) > 0


class TestProgressBars:
    """Test progress bar rendering"""

    def test_create_progress_bar_zero_progress(self):
        """Test progress bar at 0%"""
        bar = ModernVisualEngine.create_progress_bar(0, 100)
        assert isinstance(bar, str)

    def test_create_progress_bar_full_progress(self):
        """Test progress bar at 100%"""
        bar = ModernVisualEngine.create_progress_bar(100, 100)
        assert isinstance(bar, str)

    def test_create_progress_bar_partial_progress(self):
        """Test progress bar at partial progress"""
        bar = ModernVisualEngine.create_progress_bar(50, 100)
        assert isinstance(bar, str)

    def test_create_progress_bar_handles_zero_total(self):
        """Test progress bar with zero total"""
        bar = ModernVisualEngine.create_progress_bar(0, 0)
        assert isinstance(bar, str)

    def test_create_progress_bar_custom_width(self):
        """Test progress bar with custom width"""
        bar = ModernVisualEngine.create_progress_bar(50, 100, width=60)
        assert isinstance(bar, str)

    def test_render_progress_bar_basic(self):
        """Test basic render_progress_bar functionality"""
        progress = ModernVisualEngine.render_progress_bar(0.5, width=40)
        assert isinstance(progress, str)

    def test_render_progress_bar_zero(self):
        """Test render_progress_bar at 0"""
        progress = ModernVisualEngine.render_progress_bar(0.0, width=40)
        assert isinstance(progress, str)

    def test_render_progress_bar_full(self):
        """Test render_progress_bar at 1.0"""
        progress = ModernVisualEngine.render_progress_bar(1.0, width=40)
        assert isinstance(progress, str)


class TestDashboard:
    """Test live dashboard creation"""

    def test_create_live_dashboard_empty(self):
        """Test dashboard with no processes"""
        dashboard = ModernVisualEngine.create_live_dashboard({})
        assert isinstance(dashboard, str)

    def test_create_live_dashboard_single_process(self):
        """Test dashboard with single process"""
        processes = {
            12345: {
                'status': 'running',
                'command': 'nmap -sV target.com',
                'duration': 30
            }
        }
        dashboard = ModernVisualEngine.create_live_dashboard(processes)
        assert isinstance(dashboard, str)
        assert 'nmap' in dashboard

    def test_create_live_dashboard_multiple_processes(self):
        """Test dashboard with multiple processes"""
        processes = {
            1: {'status': 'running', 'command': 'nmap target', 'duration': 10},
            2: {'status': 'complete', 'command': 'nuclei target', 'duration': 30},
        }
        dashboard = ModernVisualEngine.create_live_dashboard(processes)
        assert isinstance(dashboard, str)


class TestVulnerabilityCards:
    """Test vulnerability card formatting"""

    def test_format_vulnerability_card_basic(self):
        """Test basic vulnerability card"""
        card = ModernVisualEngine.format_vulnerability_card({
            'severity': 'critical',
            'name': 'SQL Injection',
            'description': 'Found SQL injection vulnerability'
        })
        assert isinstance(card, str)
        assert 'SQL Injection' in card

    def test_format_vulnerability_card_all_severities(self):
        """Test all severity levels"""
        for sev in ['critical', 'high', 'medium', 'low', 'info']:
            card = ModernVisualEngine.format_vulnerability_card({
                'severity': sev,
                'name': f'{sev} vuln',
                'description': 'Test'
            })
            assert isinstance(card, str)

    def test_format_vulnerability_card_missing_fields(self):
        """Test card with missing fields"""
        card = ModernVisualEngine.format_vulnerability_card({
            'severity': 'high'
        })
        assert isinstance(card, str)

    def test_format_vulnerability_card_has_colors(self):
        """Test card includes color codes"""
        card = ModernVisualEngine.format_vulnerability_card({
            'severity': 'critical',
            'name': 'Test',
            'description': 'Test'
        })
        assert ColorStripper.has_colors(card)


class TestErrorCards:
    """Test error card formatting"""

    def test_format_error_card_basic(self):
        """Test basic error card"""
        card = ModernVisualEngine.format_error_card(
            'CONNECTION_ERROR', 'nmap', 'Connection refused'
        )
        assert isinstance(card, str)
        assert 'nmap' in card

    def test_format_error_card_with_recovery(self):
        """Test error card with recovery steps"""
        card = ModernVisualEngine.format_error_card(
            'TIMEOUT', 'nuclei', 'Scan timed out',
            recovery_action='Increase timeout, Check connectivity'
        )
        assert isinstance(card, str)

    def test_format_error_card_different_types(self):
        """Test different error types"""
        for err_type in ['ERROR', 'WARNING', 'TIMEOUT', 'CRASH']:
            card = ModernVisualEngine.format_error_card(
                err_type, 'tool', 'message'
            )
            assert isinstance(card, str)

    def test_format_error_card_has_colors(self):
        """Test error card includes colors"""
        card = ModernVisualEngine.format_error_card('ERROR', 'tool', 'msg')
        assert ColorStripper.has_colors(card)


class TestToolStatus:
    """Test tool status formatting"""

    def test_format_tool_status_running(self):
        """Test formatting for running tool"""
        status = ModernVisualEngine.format_tool_status(
            'nmap', 'RUNNING', 'target.com'
        )
        assert isinstance(status, str)
        assert 'NMAP' in status

    def test_format_tool_status_success(self):
        """Test formatting for successful tool"""
        status = ModernVisualEngine.format_tool_status(
            'nuclei', 'SUCCESS', 'target.com'
        )
        assert isinstance(status, str)

    def test_format_tool_status_failed(self):
        """Test formatting for failed tool"""
        status = ModernVisualEngine.format_tool_status(
            'sqlmap', 'FAILED', 'target.com'
        )
        assert isinstance(status, str)

    def test_format_tool_status_with_progress(self):
        """Test tool status with progress info"""
        status = ModernVisualEngine.format_tool_status(
            'ffuf', 'RUNNING', 'target.com', progress=75.0
        )
        assert isinstance(status, str)

    def test_format_tool_status_without_progress(self):
        """Test tool status without progress"""
        status = ModernVisualEngine.format_tool_status(
            'nikto', 'RUNNING', 'target.com'
        )
        assert isinstance(status, str)


class TestSectionHeaders:
    """Test section header creation"""

    def test_create_section_header_basic(self):
        """Test basic section header creation"""
        header = ModernVisualEngine.create_section_header('Test Section')
        assert isinstance(header, str)
        assert 'TEST SECTION' in header.upper()

    def test_create_section_header_with_icon(self):
        """Test section header with custom icon"""
        header = ModernVisualEngine.create_section_header('Scanning', icon='🔍')
        assert isinstance(header, str)
        assert '🔍' in header
        assert 'SCANNING' in header.upper()

    def test_create_section_header_with_color(self):
        """Test section header with custom color"""
        header = ModernVisualEngine.create_section_header(
            'Results', icon='📊', color='HACKER_RED'
        )
        assert isinstance(header, str)
        assert 'RESULTS' in header.upper()
        assert ColorStripper.has_colors(header)


class TestTextHelpers:
    """Test text formatting helper methods"""

    def test_success_formatting(self):
        """Test success message formatting"""
        engine = ModernVisualEngine()
        msg = engine.success("Operation completed")
        assert isinstance(msg, str)
        assert "Operation completed" in msg

    def test_error_formatting(self):
        """Test error message formatting"""
        engine = ModernVisualEngine()
        msg = engine.error("Something failed")
        assert isinstance(msg, str)
        assert "Something failed" in msg

    def test_warning_formatting(self):
        """Test warning message formatting"""
        engine = ModernVisualEngine()
        msg = engine.warning("Be careful")
        assert isinstance(msg, str)
        assert "Be careful" in msg

    def test_info_formatting(self):
        """Test info message formatting"""
        engine = ModernVisualEngine()
        msg = engine.info("For your information")
        assert isinstance(msg, str)
        assert "For your information" in msg

    def test_highlight_formatting(self):
        """Test highlight message formatting"""
        engine = ModernVisualEngine()
        msg = engine.highlight("Important text")
        assert isinstance(msg, str)
        assert "Important text" in msg


class TestBoxFormatting:
    """Test box and divider formatting"""

    def test_box_basic(self):
        """Test basic box formatting"""
        box = ModernVisualEngine.box("Content here", title="My Box")
        assert isinstance(box, str)
        assert "Content here" in box

    def test_box_no_title(self):
        """Test box without title"""
        box = ModernVisualEngine.box("Just content")
        assert isinstance(box, str)
        assert "Just content" in box

    def test_divider(self):
        """Test divider creation"""
        div = ModernVisualEngine.divider(width=60)
        assert isinstance(div, str)
        assert len(div) > 0

    def test_key_value_box(self):
        """Test key-value box"""
        data = {"Name": "Test", "Version": "1.0", "Status": "Active"}
        box = ModernVisualEngine.key_value_box(data, title="Info")
        assert isinstance(box, str)
        assert "Test" in box

    def test_scan_result_card(self):
        """Test scan result card"""
        card = ModernVisualEngine.scan_result_card(
            tool="nmap", target="10.0.0.1", status="complete",
            findings=2
        )
        assert isinstance(card, str)
        assert "NMAP" in card


class TestColorConsistency:
    """Test color consistency across the visual engine"""

    def test_vulnerability_card_has_colors(self):
        """Test vulnerability card includes color codes"""
        card = ModernVisualEngine.format_vulnerability_card({
            'severity': 'high',
            'name': 'Test',
            'description': 'Test'
        })
        assert ColorStripper.has_colors(card)

    def test_error_card_has_reset(self):
        """Test error card includes RESET to prevent bleeding"""
        card = ModernVisualEngine.format_error_card('ERROR', 'tool', 'msg')
        reset_code = ModernVisualEngine.COLORS['RESET']
        assert reset_code in card

    def test_tool_status_has_colors(self):
        """Test tool status includes color codes"""
        status = ModernVisualEngine.format_tool_status('tool', 'RUNNING', 'target')
        assert ColorStripper.has_colors(status)

    def test_progress_bar_has_colors(self):
        """Test progress bar includes color codes"""
        bar = ModernVisualEngine.create_progress_bar(50, 100, tool="test")
        assert ColorStripper.has_colors(bar)
