#!/usr/bin/env python3
"""
Kraken AI v4.6.1 "VoidSpectre" - Automated Setup Script
======================================================

Usage: python3 setup.py

What it does:
1. Creates required directories
2. Creates Python virtual environment  
3. Installs dependencies
4. Configures Redis (optional)
5. Creates startup scripts
6. Validates the installation
"""

import os
import sys
import subprocess
import shutil

VERSION = "4.6.1"
CODENAME = "VoidSpectre"
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

# ANSI colors
G = "\033[92m"
Y = "\033[93m"
R = "\033[91m"
C = "\033[96m"
B = "\033[1m"
X = "\033[0m"

def print_banner():
    print(f"""
{G}╔══════════════════════════════════════════════════════════════════════════╗{X}
{G}║{X}  {B}{C}Kraken AI Setup Script{X}                      {Y}v{VERSION} "{CODENAME}"{X}  {G}║{X}
{G}╚══════════════════════════════════════════════════════════════════════════╝{X}
""")

def run_cmd(cmd, check=True, capture=False):
    try:
        result = subprocess.run(cmd, shell=True, check=check, capture_output=capture, text=True)
        return result.returncode == 0, result.stdout if capture else ""
    except subprocess.CalledProcessError as e:
        return False, str(e)

def create_directories():
    print(f"\n{C}[1/6] Creating directories...{X}")
    for d in ['memory', 'logs', 'sessions', 'awareness', 'cache', '.keys']:
        os.makedirs(os.path.join(PROJECT_DIR, d), exist_ok=True)
        print(f"  {G}✓{X} {d}/")
    return True

def create_venv():
    print(f"\n{C}[2/6] Creating virtual environment...{X}")
    venv = os.path.join(PROJECT_DIR, 'kraken_env')
    if os.path.exists(venv):
        shutil.rmtree(venv)
    success, _ = run_cmd(f"python3 -m venv {venv}")
    print(f"  {G}✓{X} kraken_env/" if success else f"  {R}✗{X} Failed")
    return success

def install_deps():
    print(f"\n{C}[3/6] Installing dependencies...{X}")
    pip = os.path.join(PROJECT_DIR, 'kraken_env', 'bin', 'pip')
    for pkg in ['flask', 'redis', 'cryptography', 'pyyaml', 'requests', 'aiohttp', 'psutil', 'gunicorn']:
        success, _ = run_cmd(f"{pip} install --quiet {pkg}")
        print(f"  {G if success else R}{'✓' if success else '✗'}{X} {pkg}")
    return True

def configure_redis():
    print(f"\n{C}[4/6] Redis configuration...{X}")
    if shutil.which('redis-server'):
        print(f"  {G}✓{X} Redis found (will use if available)")
    else:
        print(f"  {Y}⚠{X} Redis not installed (using in-memory cache)")
    return True

def create_scripts():
    print(f"\n{C}[5/6] Creating startup scripts...{X}")
    
    with open(os.path.join(PROJECT_DIR, 'start.sh'), 'w') as f:
        f.write(f'#!/bin/bash\ncd "$(dirname "$0")"\nsource kraken_env/bin/activate\npython3 kraken_server.py "$@"\n')
    os.chmod(os.path.join(PROJECT_DIR, 'start.sh'), 0o755)
    print(f"  {G}✓{X} start.sh")
    
    with open(os.path.join(PROJECT_DIR, 'start_mcp.sh'), 'w') as f:
        f.write(f'#!/bin/bash\ncd "$(dirname "$0")"\nsource kraken_env/bin/activate\npython3 kraken_mcp.py --server http://localhost:8888 "$@"\n')
    os.chmod(os.path.join(PROJECT_DIR, 'start_mcp.sh'), 0o755)
    print(f"  {G}✓{X} start_mcp.sh")
    
    with open(os.path.join(PROJECT_DIR, 'mcp_config.json'), 'w') as f:
        f.write(f'{{\n  "mcpServers": {{\n    "kraken-ai": {{\n      "command": "{PROJECT_DIR}/kraken_env/bin/python3",\n      "args": ["{PROJECT_DIR}/kraken_mcp.py", "--server", "http://localhost:8888"]\n    }}\n  }}\n}}\n')
    print(f"  {G}✓{X} mcp_config.json")
    return True

def validate():
    print(f"\n{C}[6/6] Validating...{X}")
    py = os.path.join(PROJECT_DIR, 'kraken_env', 'bin', 'python3')
    test = '''
import sys; sys.path.insert(0,".")
try:
    from core.visual import VERSION; print(f"visual:PASS:{VERSION}")
except Exception as e: print(f"visual:FAIL:{e}")
try:
    from core.cache import KrakenCache; print("cache:PASS:OK")  
except Exception as e: print(f"cache:FAIL:{e}")
try:
    from core.persistent_memory import PersistentMemoryEngine; print("memory:PASS:OK")
except Exception as e: print(f"memory:FAIL:{e}")
try:
    from api.routes.core import core_bp; print("routes:PASS:OK")
except Exception as e: print(f"routes:FAIL:{e}")
'''
    success, out = run_cmd(f'cd {PROJECT_DIR} && {py} -c "{test}"', capture=True)
    all_pass = True
    for line in out.strip().split('\n'):
        if ':' in line:
            parts = line.split(':')
            if len(parts) >= 3:
                name, status = parts[0], parts[1]
                symbol = f"{G}✓{X}" if status == "PASS" else f"{R}✗{X}"
                print(f"  {symbol} {name}")
                if status != "PASS": all_pass = False
    return all_pass

def main():
    print_banner()
    for func in [create_directories, create_venv, install_deps, configure_redis, create_scripts, validate]:
        if not func():
            print(f"\n{R}Setup failed{X}")
            return 1
    print(f"""
{G}╔══════════════════════════════════════════════════════════════════════════╗{X}
{G}║{X}  {B}Setup Complete!{X}                                                        {G}║{X}
{G}╠══════════════════════════════════════════════════════════════════════════╣{X}
{G}║{X}  Start server:  {C}./start.sh{X}                                              {G}║{X}
{G}║{X}  MCP config:    {C}cat mcp_config.json{X}                                     {G}║{X}
{G}╚══════════════════════════════════════════════════════════════════════════╝{X}
""")
    return 0

if __name__ == "__main__":
    sys.exit(main())
