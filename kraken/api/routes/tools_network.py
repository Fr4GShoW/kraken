"""
Network Security Tools API Routes - v4.6.1 "VoidSpectre"
Handles network scanning, enumeration, and reconnaissance tools

BULLETPROOF version with defensive checks.
"""

import logging
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)

# Create blueprint
tools_network_bp = Blueprint('tools_network', __name__, url_prefix='/api/tools')

# Dependencies will be injected via init_app
_execute_command = None
_execute_command_with_recovery = None


def init_app(exec_command, exec_command_with_recovery):
    """Initialize blueprint with dependencies"""
    global _execute_command, _execute_command_with_recovery
    _execute_command = exec_command
    _execute_command_with_recovery = exec_command_with_recovery
    logger.info("✅ Network tools routes initialized")


def _get_execute_command():
    """Get execute_command with fallback"""
    global _execute_command
    if _execute_command is not None:
        return _execute_command
    
    try:
        from core.execution import execute_command
        _execute_command = execute_command
        logger.warning("⚠️ execute_command loaded via fallback in tools_network")
        return _execute_command
    except ImportError:
        return None


def _get_execute_command_with_recovery():
    """Get execute_command_with_recovery with fallback"""
    global _execute_command_with_recovery
    if _execute_command_with_recovery is not None:
        return _execute_command_with_recovery
    
    try:
        from core.execution import execute_command_with_recovery
        _execute_command_with_recovery = execute_command_with_recovery
        logger.warning("⚠️ execute_command_with_recovery loaded via fallback")
        return _execute_command_with_recovery
    except ImportError:
        return None


def _safe_execute(command: str, use_cache: bool = True):
    """Safely execute a command with proper error handling"""
    exec_cmd = _get_execute_command()
    if exec_cmd is None:
        return {
            "success": False,
            "error": "Command execution not available - server may need restart",
            "stdout": "",
            "stderr": ""
        }
    try:
        return exec_cmd(command, use_cache=use_cache)
    except Exception as e:
        logger.error(f"❌ Execution error: {e}")
        return {"success": False, "error": str(e), "stdout": "", "stderr": str(e)}


def _safe_execute_with_recovery(tool_name: str, command: str, params: dict):
    """Safely execute with recovery, falling back to regular execute"""
    exec_cmd = _get_execute_command_with_recovery()
    if exec_cmd is not None:
        try:
            return exec_cmd(tool_name, command, params)
        except Exception as e:
            logger.warning(f"⚠️ Recovery execution failed: {e}, using regular execute")
    
    # Fallback to regular execute
    return _safe_execute(command)


@tools_network_bp.route("/nmap", methods=["POST"])
def nmap():
    """Execute nmap scan with enhanced logging, caching, and intelligent error handling"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        scan_type = params.get("scan_type", "-sCV")
        ports = params.get("ports", "")
        additional_args = params.get("additional_args", "-T4 -Pn")
        use_recovery = params.get("use_recovery", True)

        if not target:
            logger.warning("🎯 Nmap called without target parameter")
            return jsonify({
                "success": False,
                "error": "Target parameter is required"
            }), 400

        command = f"nmap {scan_type}"

        if ports:
            command += f" -p {ports}"

        if additional_args:
            command += f" {additional_args}"

        command += f" {target}"

        logger.info(f"🔍 Starting Nmap scan: {target}")

        # Use intelligent error handling if enabled
        if use_recovery:
            tool_params = {
                "target": target,
                "scan_type": scan_type,
                "ports": ports,
                "additional_args": additional_args
            }
            result = _safe_execute_with_recovery("nmap", command, tool_params)
        else:
            result = _safe_execute(command)

        logger.info(f"📊 Nmap scan completed for {target}")
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in nmap endpoint: {str(e)}")
        return jsonify({
            "success": False,
            "error": f"Server error: {str(e)}"
        }), 500


@tools_network_bp.route("/nmap-advanced", methods=["POST"])
def nmap_advanced():
    """Execute advanced nmap scan with comprehensive options"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        scan_type = params.get("scan_type", "-sCV")
        ports = params.get("ports", "")
        scripts = params.get("scripts", "")
        output_format = params.get("output_format", "")
        timing = params.get("timing", "T4")
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"nmap {scan_type} -{timing}"

        if ports:
            command += f" -p {ports}"
        if scripts:
            command += f" --script={scripts}"
        if output_format:
            command += f" -o{output_format} /tmp/nmap_output"
        if additional_args:
            command += f" {additional_args}"

        command += f" {target}"

        logger.info(f"🔍 Starting advanced Nmap scan: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in nmap-advanced endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/rustscan", methods=["POST"])
def rustscan():
    """Execute Rustscan for ultra-fast port scanning with enhanced logging"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        ports = params.get("ports", "1-65535")
        batch_size = params.get("batch_size", 1500)
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"rustscan -a {target} -r {ports} -b {batch_size}"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🦀 Starting Rustscan: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in rustscan endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/masscan", methods=["POST"])
def masscan():
    """Execute Masscan for ultra-fast port scanning"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        ports = params.get("ports", "1-65535")
        rate = params.get("rate", 1000)
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"masscan {target} -p{ports} --rate={rate}"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"⚡ Starting Masscan: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in masscan endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/arp-scan", methods=["POST"])
def arp_scan():
    """Execute ARP scan for local network discovery"""
    try:
        params = request.json or {}
        interface = params.get("interface", "eth0")
        target = params.get("target", "")
        additional_args = params.get("additional_args", "")

        command = f"arp-scan --interface={interface}"
        if target:
            command += f" {target}"
        else:
            command += " --localnet"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"📡 Starting ARP scan on {interface}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in arp-scan endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/nbtscan", methods=["POST"])
def nbtscan():
    """Execute NBTscan for NetBIOS scanning"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        additional_args = params.get("additional_args", "-r")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"nbtscan {additional_args} {target}"
        logger.info(f"📡 Starting NBTscan: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in nbtscan endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/enum4linux", methods=["POST"])
def enum4linux():
    """Execute enum4linux for Windows/Samba enumeration"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        options = params.get("options", "-a")
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"enum4linux {options} {target}"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🪟 Starting enum4linux: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in enum4linux endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/netexec", methods=["POST"])
@tools_network_bp.route("/nxc", methods=["POST"])
def netexec():
    """Execute NetExec (nxc) for network enumeration"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        protocol = params.get("protocol", "smb")
        username = params.get("username", "")
        password = params.get("password", "")
        module = params.get("module", "")
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"nxc {protocol} {target}"
        if username:
            command += f" -u '{username}'"
        if password:
            command += f" -p '{password}'"
        if module:
            command += f" -M {module}"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🔗 Starting NetExec ({protocol}): {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in netexec endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/responder", methods=["POST"])
def responder():
    """Execute Responder for LLMNR/NBT-NS/MDNS poisoning"""
    try:
        params = request.json or {}
        interface = params.get("interface", "eth0")
        analyze_mode = params.get("analyze_mode", True)
        additional_args = params.get("additional_args", "")

        command = f"responder -I {interface}"
        if analyze_mode:
            command += " -A"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🎣 Starting Responder on {interface}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in responder endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/smbmap", methods=["POST"])
def smbmap():
    """Execute SMBMap for SMB share enumeration"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        username = params.get("username", "")
        password = params.get("password", "")
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"smbmap -H {target}"
        if username:
            command += f" -u '{username}'"
        if password:
            command += f" -p '{password}'"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"📁 Starting SMBMap: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in smbmap endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


# ============================================================================
# RECONNAISSANCE TOOLS (amass, subfinder, autorecon, enum4linux-ng)
# Added to fix MCP↔Server route mapping
# ============================================================================

@tools_network_bp.route("/amass", methods=["POST"])
def amass():
    """Execute Amass for subdomain enumeration with enhanced logging"""
    try:
        params = request.json or {}
        domain = params.get("domain", "")
        mode = params.get("mode", "enum")
        additional_args = params.get("additional_args", "")

        if not domain:
            return jsonify({"success": False, "error": "Domain parameter is required"}), 400

        command = f"amass {mode} -d {domain}"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🌐 Starting Amass {mode}: {domain}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in amass endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/subfinder", methods=["POST"])
def subfinder():
    """Execute Subfinder for passive subdomain enumeration"""
    try:
        params = request.json or {}
        domain = params.get("domain", "")
        silent = params.get("silent", False)
        all_sources = params.get("all_sources", False)
        additional_args = params.get("additional_args", "")

        if not domain:
            return jsonify({"success": False, "error": "Domain parameter is required"}), 400

        command = f"subfinder -d {domain}"
        if silent:
            command += " -silent"
        if all_sources:
            command += " -all"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🔍 Starting Subfinder: {domain}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in subfinder endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/autorecon", methods=["POST"])
def autorecon():
    """Execute AutoRecon for comprehensive automated reconnaissance"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        output_dir = params.get("output_dir", "/tmp/autorecon")
        port_scans = params.get("port_scans", "top-100-ports")
        service_scans = params.get("service_scans", "default")
        heartbeat = params.get("heartbeat", 60)
        timeout = params.get("timeout", 300)
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"autorecon {target} -o {output_dir}"
        if port_scans != "default":
            command += f" --ports {port_scans}"
        if heartbeat:
            command += f" --heartbeat {heartbeat}"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🤖 Starting AutoRecon: {target}")
        result = _safe_execute(command, timeout=timeout)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in autorecon endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@tools_network_bp.route("/enum4linux-ng", methods=["POST"])
def enum4linux_ng():
    """Execute Enum4linux-ng for advanced SMB/LDAP enumeration"""
    try:
        params = request.json or {}
        target = params.get("target", "")
        username = params.get("username", "")
        password = params.get("password", "")
        domain = params.get("domain", "")
        shares = params.get("shares", True)
        users = params.get("users", True)
        groups = params.get("groups", True)
        policy = params.get("policy", True)
        additional_args = params.get("additional_args", "")

        if not target:
            return jsonify({"success": False, "error": "Target parameter is required"}), 400

        command = f"enum4linux-ng {target}"
        if username:
            command += f" -u '{username}'"
        if password:
            command += f" -p '{password}'"
        if domain:
            command += f" -d '{domain}'"
        if shares:
            command += " -S"
        if users:
            command += " -U"
        if groups:
            command += " -G"
        if policy:
            command += " -P"
        if additional_args:
            command += f" {additional_args}"

        logger.info(f"🔐 Starting Enum4linux-ng: {target}")
        result = _safe_execute(command)
        return jsonify(result)

    except Exception as e:
        logger.error(f"💥 Error in enum4linux-ng endpoint: {str(e)}")
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500
