"""
Core/Utility API Routes - v4.6.1 "VoidSpectre"
Handles health checks, command execution, payload generation, cache management, and telemetry

BULLETPROOF version with defensive checks for all dependencies.
"""

import logging
import time
import traceback
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)

# Create blueprint without prefix (health route needs to be at root, others at /api)
core_bp = Blueprint('core', __name__)

# Dependencies will be injected via init_app
_execute_command = None
_cache = None
_telemetry = None
_file_manager = None
_initialized = False


def init_app(exec_cmd, cache_obj, telemetry_obj, file_mgr):
    """Initialize blueprint with dependencies"""
    global _execute_command, _cache, _telemetry, _file_manager, _initialized
    _execute_command = exec_cmd
    _cache = cache_obj
    _telemetry = telemetry_obj
    _file_manager = file_mgr
    _initialized = True
    logger.info("✅ Core routes initialized with all dependencies")


def _get_execute_command():
    """Get execute_command function, with fallback if not initialized"""
    global _execute_command
    
    if _execute_command is not None:
        return _execute_command
    
    # Try to import directly as fallback
    try:
        from core.execution import execute_command as exec_cmd
        _execute_command = exec_cmd
        logger.warning("⚠️ execute_command loaded via fallback import")
        return _execute_command
    except ImportError as e:
        logger.error(f"❌ Could not load execute_command: {e}")
        return None


def _get_cache():
    """Get cache instance, with fallback"""
    global _cache
    
    if _cache is not None:
        return _cache
    
    try:
        from core.cache import KrakenCache
        _cache = KrakenCache()
        logger.warning("⚠️ Cache loaded via fallback")
        return _cache
    except ImportError:
        return None


def _get_file_manager():
    """Get file manager, with fallback"""
    global _file_manager
    
    if _file_manager is not None:
        return _file_manager
    
    try:
        from core.file_manager import FileManager
        _file_manager = FileManager()
        logger.warning("⚠️ FileManager loaded via fallback")
        return _file_manager
    except ImportError:
        return None


# Health check route - no prefix (registered separately)
@core_bp.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint with comprehensive tool detection (v4.6.1 VoidSpectre)"""
    import shutil
    
    essential_tools = [
        "nmap", "gobuster", "dirb", "nikto", "sqlmap", "hydra", "john", "hashcat"
    ]

    network_tools = [
        "rustscan", "masscan", "autorecon", "nbtscan", "arp-scan", "responder",
        "nxc", "enum4linux-ng", "rpcclient", "enum4linux"
    ]

    web_security_tools = [
        "ffuf", "feroxbuster", "dirsearch", "dotdotpwn", "xsser", "wfuzz",
        "gau", "waybackurls", "arjun", "paramspider", "x8", "jaeles", "dalfox",
        "httpx", "wafw00f", "burpsuite", "zaproxy", "katana", "hakrawler"
    ]

    vuln_scanning_tools = [
        "nuclei", "wpscan", "graphql-scanner", "jwt-analyzer"
    ]

    password_tools = [
        "medusa", "patator", "hash-identifier", "ophcrack", "hashcat-utils"
    ]

    binary_tools = [
        "gdb", "radare2", "binwalk", "ropgadget", "checksec", "objdump",
        "ghidra", "pwntools", "one-gadget", "ropper", "angr", "libc-database",
        "pwninit"
    ]

    forensics_tools = [
        "volatility3", "vol", "steghide", "hashpump", "foremost", "exiftool",
        "strings", "xxd", "file", "photorec", "testdisk", "scalpel", "bulk-extractor",
        "stegsolve", "zsteg", "outguess"
    ]

    cloud_tools = [
        "prowler", "scout-suite", "trivy", "kube-hunter", "kube-bench",
        "docker-bench-security", "checkov", "terrascan", "falco", "clair"
    ]

    osint_tools = [
        "amass", "subfinder", "fierce", "dnsenum", "theharvester", "sherlock",
        "social-analyzer", "recon-ng", "maltego", "spiderfoot", "shodan-cli",
        "censys-cli", "have-i-been-pwned"
    ]

    exploitation_tools = [
        "metasploit", "exploit-db", "searchsploit"
    ]

    api_tools = [
        "api-schema-analyzer", "postman", "insomnia", "curl", "httpie", "anew", "qsreplace", "uro"
    ]

    wireless_tools = [
        "kismet", "wireshark", "tshark", "tcpdump"
    ]

    additional_tools = [
        "smbmap", "volatility", "sleuthkit", "autopsy", "evil-winrm",
        "paramspider", "airmon-ng", "airodump-ng", "aireplay-ng", "aircrack-ng",
        "msfvenom", "msfconsole"
    ]

    all_tools = (
        essential_tools + network_tools + web_security_tools + vuln_scanning_tools +
        password_tools + binary_tools + forensics_tools + cloud_tools +
        osint_tools + exploitation_tools + api_tools + wireless_tools + additional_tools
    )
    
    # Use shutil.which for FAST tool detection (no subprocess overhead)
    tools_status = {tool: shutil.which(tool) is not None for tool in all_tools}

    all_essential_tools_available = all(tools_status.get(tool, False) for tool in essential_tools)

    category_stats = {
        "essential": {"total": len(essential_tools), "available": sum(1 for tool in essential_tools if tools_status.get(tool, False))},
        "network": {"total": len(network_tools), "available": sum(1 for tool in network_tools if tools_status.get(tool, False))},
        "web_security": {"total": len(web_security_tools), "available": sum(1 for tool in web_security_tools if tools_status.get(tool, False))},
        "vuln_scanning": {"total": len(vuln_scanning_tools), "available": sum(1 for tool in vuln_scanning_tools if tools_status.get(tool, False))},
        "password": {"total": len(password_tools), "available": sum(1 for tool in password_tools if tools_status.get(tool, False))},
        "binary": {"total": len(binary_tools), "available": sum(1 for tool in binary_tools if tools_status.get(tool, False))},
        "forensics": {"total": len(forensics_tools), "available": sum(1 for tool in forensics_tools if tools_status.get(tool, False))},
        "cloud": {"total": len(cloud_tools), "available": sum(1 for tool in cloud_tools if tools_status.get(tool, False))},
        "osint": {"total": len(osint_tools), "available": sum(1 for tool in osint_tools if tools_status.get(tool, False))},
        "exploitation": {"total": len(exploitation_tools), "available": sum(1 for tool in exploitation_tools if tools_status.get(tool, False))},
        "api": {"total": len(api_tools), "available": sum(1 for tool in api_tools if tools_status.get(tool, False))},
        "wireless": {"total": len(wireless_tools), "available": sum(1 for tool in wireless_tools if tools_status.get(tool, False))},
        "additional": {"total": len(additional_tools), "available": sum(1 for tool in additional_tools if tools_status.get(tool, False))}
    }
    
    # Get optional stats safely
    cache_stats = {}
    telemetry_stats = {}
    uptime = 0
    
    try:
        cache = _get_cache()
        if cache and hasattr(cache, 'status'):
            cache_stats = cache.status()
    except Exception:
        pass
        
    try:
        if _telemetry and hasattr(_telemetry, 'get_stats'):
            telemetry_stats = _telemetry.get_stats()
            if hasattr(_telemetry, 'stats') and 'start_time' in _telemetry.stats:
                uptime = time.time() - _telemetry.stats["start_time"]
    except Exception:
        pass

    return jsonify({
        "status": "healthy",
        "message": "Kraken AI v4.6.1 VoidSpectre is operational",
        "version": "4.6.1",
        "codename": "VoidSpectre",
        "tools_status": tools_status,
        "all_essential_tools_available": all_essential_tools_available,
        "total_tools_available": sum(1 for available in tools_status.values() if available),
        "total_tools_count": len(all_tools),
        "category_stats": category_stats,
        "cache_stats": cache_stats,
        "telemetry": telemetry_stats,
        "uptime": uptime,
        "execute_command_available": _get_execute_command() is not None
    })


@core_bp.route("/api/command", methods=["POST"])
def generic_command():
    """Execute any command provided in the request with enhanced logging"""
    try:
        # Get execute_command with fallback
        exec_cmd = _get_execute_command()
        
        if exec_cmd is None:
            logger.error("❌ execute_command is not available - module not initialized")
            return jsonify({
                "success": False,
                "error": "Command execution is not available. Server may need restart.",
                "hint": "The execute_command function was not properly initialized. Try restarting the server."
            }), 503
        
        params = request.json or {}
        command = params.get("command", "")
        use_cache = params.get("use_cache", True)

        if not command:
            logger.warning("Command endpoint called without command parameter")
            return jsonify({
                "success": False,
                "error": "Command parameter is required"
            }), 400

        logger.info(f"⚡ Executing command: {command}")
        result = exec_cmd(command, use_cache=use_cache)
        return jsonify(result)
    except TypeError as e:
        # This catches "NoneType is not callable" if execute_command is None
        logger.error(f"❌ execute_command not callable: {str(e)}")
        return jsonify({
            "success": False,
            "error": "Command execution is not available",
            "details": str(e)
        }), 503
    except Exception as e:
        logger.error(f"Error in command endpoint: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({
            "success": False,
            "error": f"Server error: {str(e)}"
        }), 500


@core_bp.route("/api/payloads/generate", methods=["POST"])
def generate_payload():
    """Generate large payloads for testing"""
    try:
        file_mgr = _get_file_manager()
        if file_mgr is None:
            return jsonify({
                "success": False,
                "error": "File manager not available"
            }), 503
        
        params = request.json or {}
        payload_type = params.get("type", "buffer")
        size = params.get("size", 1024)
        pattern = params.get("pattern", "A")
        filename = params.get("filename", f"payload_{int(time.time())}")

        if size > 100 * 1024 * 1024:  # 100MB limit
            return jsonify({"success": False, "error": "Payload size too large (max 100MB)"}), 400

        if payload_type == "buffer":
            content = pattern * (size // len(pattern))
        elif payload_type == "cyclic":
            # Generate cyclic pattern
            alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            content = ""
            for i in range(size):
                content += alphabet[i % len(alphabet)]
        elif payload_type == "random":
            import random
            import string
            content = ''.join(random.choices(string.ascii_letters + string.digits, k=size))
        else:
            return jsonify({"success": False, "error": "Invalid payload type"}), 400

        result = file_mgr.create_file(filename, content)
        result["payload_info"] = {
            "type": payload_type,
            "size": size,
            "pattern": pattern
        }

        logger.info(f"Generated {payload_type} payload: {filename} ({size} bytes)")
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error generating payload: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@core_bp.route("/api/cache/stats", methods=["GET"])
def cache_stats():
    """Get cache statistics"""
    try:
        cache = _get_cache()
        if cache is None:
            return jsonify({"success": False, "error": "Cache not available"}), 503
        return jsonify(cache.status())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@core_bp.route("/api/cache/clear", methods=["POST"])
def clear_cache():
    """Clear the cache"""
    cache = _get_cache()
    if cache is None:
        return jsonify({"success": False, "error": "Cache not available"}), 503
    
    try:
        cache.cache.clear_namespace()
        logger.info("Cache cleared")
        return jsonify({"success": True, "message": "Cache cleared"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@core_bp.route("/api/telemetry", methods=["GET"])
def get_telemetry():
    """Get system telemetry"""
    try:
        if _telemetry is None:
            return jsonify({"success": False, "error": "Telemetry not available"}), 503
        return jsonify(_telemetry.get_stats())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# For backward compatibility - expose the function directly
def get_execute_command():
    """Get the execute_command function (for other modules)"""
    return _get_execute_command()
