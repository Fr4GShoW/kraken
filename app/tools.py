"""
Kraken AI — security tool installer (Linux + Windows)
======================================================

Installs the external programs the Kraken server drives (nmap, nuclei, ffuf,
sqlmap, …) with the best method for each platform:

  apt     Kali / Debian / Ubuntu packages (needs sudo; pkexec from the GUI)
  github  official release binaries, downloaded into Kraken's toolbin folder
  pip     Python tools, installed into Kraken's own environment
  winget  Windows apps (nmap, Wireshark, Burp, ZAP, ExifTool)

Methods are tried in order; the first one that works wins. The server is
started with toolbin + the venv on its PATH, so tools are found immediately.
"""

from __future__ import annotations

import io
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass, field

import core

IS_WIN = core.IS_WIN
ARCH = "arm64" if platform.machine().lower() in ("aarch64", "arm64") else "amd64"
WSL_HINT = "Linux-only — on Windows use Kali in WSL:  wsl --install -d kali-linux"


@dataclass
class Tool:
    name: str                 # display name
    bins: tuple[str, ...]     # executables the server looks for (any one = installed)
    group: str
    desc: str
    apt: str = ""             # Debian/Kali package
    pip: str = ""             # PyPI package (installed into the Kraken venv)
    github: str = ""          # owner/repo with release binaries
    assets: dict = field(default_factory=dict)  # "<os>-<arch>" -> regex on asset name
    winget: str = ""          # winget package id
    manual: str = ""          # where to get it when nothing automatic exists
    linux_prefer_github: bool = False  # newest upstream build instead of apt

    def methods(self) -> list[tuple[str, str]]:
        key = f"{'windows' if IS_WIN else 'linux'}-{ARCH}"
        gh = [("github", key)] if self.github and key in self.assets else []
        if IS_WIN:
            m = gh + ([("winget", self.winget)] if self.winget else [])
            m += [("pip", self.pip)] if self.pip else []
        else:
            apt = [("apt", self.apt)] if self.apt and shutil.which("apt-get") else []
            m = (gh + apt) if self.linux_prefer_github else (apt + gh)
            m += [("pip", self.pip)] if self.pip else []
        return m

    @property
    def installable(self) -> bool:
        return bool(self.methods())

    @property
    def hint(self) -> str:
        if self.installable:
            return ""
        return self.manual or (WSL_HINT if IS_WIN else "install it with your package manager")


def _pd(name: str) -> dict:
    """ProjectDiscovery naming: <tool>_<ver>_<os>_<arch>.zip"""
    return {f"{o}-{a}": rf"^{name}_[\d.]+_{o}_{a}\.zip$"
            for o in ("linux", "windows") for a in ("amd64", "arm64")}


def _tnn(name: str) -> dict:
    """tomnomnom naming: <tool>-<os>-amd64-<ver>.tgz|zip"""
    return {"linux-amd64": rf"^{name}-linux-amd64-[\d.]+\.tgz$",
            "windows-amd64": rf"^{name}-windows-amd64-[\d.]+\.zip$"}


CATALOG: list[Tool] = [
    # ── network ─────────────────────────────────────────────────────────────
    Tool("Nmap", ("nmap",), "Network", "Port scanner and service detection",
         apt="nmap", winget="Insecure.Nmap"),
    Tool("RustScan", ("rustscan",), "Network", "Very fast port scanner",
         apt="rustscan", github="bee-san/RustScan",
         assets={"windows-amd64": r"^x86_64-windows-rustscan\.exe\.zip$"}),
    Tool("Masscan", ("masscan",), "Network", "Internet-scale port scanner", apt="masscan"),
    Tool("Hydra", ("hydra",), "Passwords", "Online login brute-forcer", apt="hydra"),
    Tool("NetBIOS scan", ("nbtscan",), "Network", "NetBIOS name scanner", apt="nbtscan"),
    Tool("enum4linux-ng", ("enum4linux-ng",), "Network", "SMB/Windows enumeration",
         apt="enum4linux-ng"),
    Tool("SMBMap", ("smbmap",), "Network", "SMB share enumeration", apt="smbmap"),
    Tool("Responder", ("responder",), "Network", "LLMNR/NBT-NS poisoner", apt="responder"),
    Tool("Wireshark / tshark", ("tshark", "wireshark"), "Network", "Packet capture and analysis",
         apt="tshark", winget="WiresharkFoundation.Wireshark"),
    # ── web ─────────────────────────────────────────────────────────────────
    Tool("Nuclei", ("nuclei",), "Web", "Template-based vulnerability scanner",
         github="projectdiscovery/nuclei", assets=_pd("nuclei"), linux_prefer_github=True),
    Tool("httpx", ("httpx",), "Web", "HTTP probing toolkit",
         github="projectdiscovery/httpx", assets=_pd("httpx"), linux_prefer_github=True),
    Tool("Katana", ("katana",), "Web", "Web crawler",
         github="projectdiscovery/katana", assets=_pd("katana"), linux_prefer_github=True),
    Tool("ffuf", ("ffuf",), "Web", "Fast web fuzzer", apt="ffuf", github="ffuf/ffuf",
         assets={"linux-amd64": r"^ffuf_[\d.]+_linux_amd64\.tar\.gz$",
                 "linux-arm64": r"^ffuf_[\d.]+_linux_arm64\.tar\.gz$",
                 "windows-amd64": r"^ffuf_[\d.]+_windows_amd64\.zip$",
                 "windows-arm64": r"^ffuf_[\d.]+_windows_arm64\.zip$"}),
    Tool("Gobuster", ("gobuster",), "Web", "Directory / DNS brute-forcer",
         apt="gobuster", github="OJ/gobuster",
         assets={"linux-amd64": r"^gobuster_Linux_x86_64\.tar\.gz$",
                 "linux-arm64": r"^gobuster_Linux_arm64\.tar\.gz$",
                 "windows-amd64": r"^gobuster_Windows_x86_64\.zip$",
                 "windows-arm64": r"^gobuster_Windows_arm64\.zip$"}),
    Tool("Feroxbuster", ("feroxbuster",), "Web", "Recursive content discovery",
         apt="feroxbuster", github="epi052/feroxbuster",
         assets={"linux-amd64": r"^x86_64-linux-feroxbuster\.tar\.gz$",
                 "windows-amd64": r"^x86_64-windows-feroxbuster\.exe\.zip$"}),
    Tool("Dalfox", ("dalfox",), "Web", "XSS scanner", apt="dalfox", github="hahwul/dalfox",
         assets={"linux-amd64": r"^dalfox-v[\d.]+-linux-x86_64\.tar\.gz$",
                 "linux-arm64": r"^dalfox-v[\d.]+-linux-aarch64\.tar\.gz$",
                 "windows-amd64": r"^dalfox-v[\d.]+-windows-x86_64\.zip$"}),
    Tool("gau", ("gau",), "Web", "Fetch known URLs (Wayback, OTX, …)", github="lc/gau",
         assets={"linux-amd64": r"^gau_[\d.]+_linux_amd64\.tar\.gz$",
                 "linux-arm64": r"^gau_[\d.]+_linux_arm64\.tar\.gz$",
                 "windows-amd64": r"^gau_[\d.]+_windows_amd64\.zip$"}),
    Tool("waybackurls", ("waybackurls",), "Web", "URLs from the Wayback Machine",
         github="tomnomnom/waybackurls", assets=_tnn("waybackurls")),
    Tool("anew", ("anew",), "Web", "Append new lines to files", github="tomnomnom/anew",
         assets=_tnn("anew")),
    Tool("qsreplace", ("qsreplace",), "Web", "Replace query-string values",
         github="tomnomnom/qsreplace", assets=_tnn("qsreplace")),
    Tool("sqlmap", ("sqlmap",), "Web", "SQL injection automation", apt="sqlmap", pip="sqlmap"),
    Tool("dirsearch", ("dirsearch",), "Web", "Web path scanner", apt="dirsearch", pip="dirsearch"),
    Tool("Arjun", ("arjun",), "Web", "HTTP parameter discovery", apt="arjun", pip="arjun"),
    Tool("wafw00f", ("wafw00f",), "Web", "WAF fingerprinting", apt="wafw00f", pip="wafw00f"),
    Tool("uro", ("uro",), "Web", "De-duplicate URL lists", pip="uro"),
    Tool("Nikto", ("nikto",), "Web", "Web server scanner", apt="nikto"),
    Tool("WPScan", ("wpscan",), "Web", "WordPress scanner", apt="wpscan"),
    Tool("Burp Suite", ("burpsuite",), "Web", "Web proxy (Community)",
         apt="burpsuite", winget="PortSwigger.BurpSuite.Community"),
    Tool("OWASP ZAP", ("zaproxy", "zap"), "Web", "Web app scanner / proxy",
         apt="zaproxy", winget="ZAP.ZAP"),
    # ── recon / OSINT ───────────────────────────────────────────────────────
    Tool("Subfinder", ("subfinder",), "Recon", "Passive subdomain discovery",
         github="projectdiscovery/subfinder", assets=_pd("subfinder"), linux_prefer_github=True),
    Tool("Amass", ("amass",), "Recon", "Attack-surface mapping", apt="amass",
         github="owasp-amass/amass",
         assets={"linux-amd64": r"^amass_linux_amd64\.tar\.gz$",
                 "linux-arm64": r"^amass_linux_arm64\.tar\.gz$",
                 "windows-amd64": r"^amass_windows_amd64\.tar\.gz$"}),
    Tool("Sherlock", ("sherlock",), "Recon", "Username search across sites",
         apt="sherlock", pip="sherlock-project"),
    Tool("Shodan CLI", ("shodan",), "Recon", "Shodan search client", pip="shodan"),
    Tool("Censys CLI", ("censys",), "Recon", "Censys search client", pip="censys"),
    # ── passwords ───────────────────────────────────────────────────────────
    Tool("John the Ripper", ("john",), "Passwords", "Offline password cracker", apt="john",
         manual="Download John (jumbo) for Windows: https://www.openwall.com/john/"),
    Tool("hashcat", ("hashcat",), "Passwords", "GPU password cracker", apt="hashcat",
         manual="Download hashcat binaries: https://hashcat.net/hashcat/"),
    # ── binary / RE / forensics ─────────────────────────────────────────────
    Tool("ROPgadget", ("ROPgadget", "ropgadget"), "Binary", "ROP gadget finder", pip="ropgadget"),
    Tool("Ropper", ("ropper",), "Binary", "ROP gadget finder", pip="ropper"),
    Tool("radare2", ("radare2", "r2"), "Binary", "Reverse-engineering framework",
         apt="radare2", manual="Download radare2 for Windows: https://github.com/radareorg/radare2/releases"),
    Tool("GDB", ("gdb",), "Binary", "Debugger", apt="gdb"),
    Tool("binwalk", ("binwalk",), "Binary", "Firmware analysis", apt="binwalk"),
    Tool("Volatility 3", ("vol", "volatility3"), "Forensics", "Memory forensics",
         pip="volatility3"),
    Tool("ExifTool", ("exiftool",), "Forensics", "File metadata", apt="libimage-exiftool-perl",
         winget="OliverBetz.ExifTool"),
    Tool("steghide", ("steghide",), "Forensics", "Steganography", apt="steghide"),
    Tool("foremost", ("foremost",), "Forensics", "File carving", apt="foremost"),
    # ── cloud ───────────────────────────────────────────────────────────────
    Tool("Trivy", ("trivy",), "Cloud", "Container / IaC vulnerability scanner",
         github="aquasecurity/trivy", linux_prefer_github=True,
         assets={"linux-amd64": r"^trivy_[\d.]+_Linux-64bit\.tar\.gz$",
                 "linux-arm64": r"^trivy_[\d.]+_Linux-ARM64\.tar\.gz$",
                 "windows-amd64": r"^trivy_[\d.]+_windows-64bit\.zip$"}),
    Tool("Checkov", ("checkov",), "Cloud", "Infrastructure-as-code scanner", pip="checkov"),
    Tool("Prowler", ("prowler",), "Cloud", "AWS/Azure/GCP security audit", pip="prowler"),
    # ── exploitation ────────────────────────────────────────────────────────
    Tool("Metasploit", ("msfconsole",), "Exploitation", "Exploitation framework",
         apt="metasploit-framework",
         manual="Windows installer: https://docs.metasploit.com/docs/using-metasploit/getting-started/nightly-installers.html"),
    Tool("SearchSploit", ("searchsploit",), "Exploitation", "Exploit-DB search",
         apt="exploitdb"),
    Tool("Impacket", ("impacket-secretsdump", "secretsdump.py"), "Exploitation",
         "Windows network protocol toolkit", apt="python3-impacket", pip="impacket"),
]


# ── status ──────────────────────────────────────────────────────────────────
def refresh_path() -> None:
    """Pick up PATH changes made by installers (winget) in this process."""
    if not IS_WIN:
        return
    import winreg
    parts: list[str] = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE,
                       r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as k:
                parts += os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]).split(";")
        except OSError:
            pass
    cur = os.environ.get("PATH", "").split(os.pathsep)
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(p for p in cur + parts if p))


def installed(t: Tool) -> str | None:
    for b in t.bins:
        p = shutil.which(b)
        if p:
            return p
    return None


def status() -> list[tuple[Tool, str | None]]:
    refresh_path()
    return [(t, installed(t)) for t in CATALOG]


# ── installers ──────────────────────────────────────────────────────────────
Log = core.Log


def _gh_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "kraken-ai-installer"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def _install_github(t: Tool, key: str, log: Log) -> None:
    rel = _gh_json(f"https://api.github.com/repos/{t.github}/releases/latest")
    pat = re.compile(t.assets[key])
    asset = next((a for a in rel.get("assets", []) if pat.match(a["name"])), None)
    if not asset:
        raise RuntimeError(f"no {key} download in {t.github} {rel.get('tag_name', '')}")
    log(f"→ downloading {asset['name']} ({asset['size'] // 1_000_000 or 1} MB)…")
    req = urllib.request.Request(asset["browser_download_url"],
                                 headers={"User-Agent": "kraken-ai-installer"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    wanted = {b.lower() for b in t.bins}
    exe = ".exe" if IS_WIN else ""
    core.TOOLS_BIN.mkdir(parents=True, exist_ok=True)
    found = 0

    def take(name: str, blob: bytes) -> None:
        nonlocal found
        base = os.path.basename(name)
        stem = base[:-4] if base.lower().endswith(".exe") else base
        if stem.lower() in wanted and (not IS_WIN or base.lower().endswith(".exe")):
            dest = core.TOOLS_BIN / (stem + exe)
            dest.write_bytes(blob)
            dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            found += 1

    n = asset["name"].lower()
    if n.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist():
                if not i.is_dir():
                    take(i.filename, z.read(i))
    elif n.endswith((".tar.gz", ".tgz")):
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
            for m in tf.getmembers():
                if m.isfile():
                    f = tf.extractfile(m)
                    if f:
                        take(m.name, f.read())
    else:
        take(asset["name"], data)
    if not found:
        raise RuntimeError(f"{asset['name']} did not contain {'/'.join(t.bins)}")
    log(f"✔ {t.name} {rel.get('tag_name', '')} → {core.TOOLS_BIN}")


def _install_pip(t: Tool, log: Log) -> None:
    if not core.VENV_PY.exists():
        raise RuntimeError("Python environment missing — run setup first")
    rc = core.run([str(core.VENV_PY), "-m", "pip", "install", "-q",
                   "--disable-pip-version-check", t.pip], log)
    if rc != 0:
        raise RuntimeError(f"pip install {t.pip} failed")
    log(f"✔ {t.name} (pip {t.pip})")


def _install_winget(t: Tool, log: Log) -> None:
    if not shutil.which("winget"):
        raise RuntimeError("winget not found — install 'App Installer' from the Microsoft Store")
    log(f"→ winget install {t.winget} (Windows may ask for permission)…")
    rc = core.run(["winget", "install", "-e", "--id", t.winget, "--silent",
                   "--accept-package-agreements", "--accept-source-agreements"], log)
    # -1978335189 = already installed
    if rc not in (0, -1978335189, 0x8A15002B):
        raise RuntimeError(f"winget exited with code {rc}")
    refresh_path()
    log(f"✔ {t.name} (winget)")


def _apt(pkgs: list[str], log: Log, gui: bool) -> bool:
    if not pkgs:
        return True
    cmd = ["apt-get", "install", "-y", "--no-install-recommends", *pkgs]
    if os.geteuid() != 0:  # type: ignore[attr-defined]
        if gui and shutil.which("pkexec"):
            cmd = ["pkexec", *cmd]
        elif shutil.which("sudo"):
            cmd = ["sudo", *cmd] if not gui else ["sudo", "-n", *cmd]
        else:
            log("✘ need root to run apt-get (no sudo/pkexec)")
            return False
    log("→ " + " ".join(cmd))
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    if gui or not os.isatty(0):
        return core.run(cmd, log, env=env) == 0
    return subprocess.call(cmd, env=env) == 0


def install(tools: list[Tool], log: Log = print, gui: bool = False) -> tuple[int, int]:
    """Install the given tools. Returns (installed_ok, failed)."""
    ok = fail = 0
    todo = [t for t in tools if not installed(t)]
    for t in tools:
        if t not in todo:
            log(f"• {t.name} already installed")
    # apt is batched into one privileged call
    apt_batch = [t for t in todo if t.methods() and t.methods()[0][0] == "apt"]
    if apt_batch:
        if _apt([t.apt for t in apt_batch], log, gui):
            for t in apt_batch:
                if installed(t):
                    ok += 1
                    log(f"✔ {t.name} (apt)")
        todo = [t for t in todo if not installed(t)]
    for t in todo:
        if not t.installable:
            log(f"! {t.name}: {t.hint}")
            fail += 1
            continue
        for kind, arg in t.methods():
            try:
                if kind == "github":
                    _install_github(t, arg, log)
                elif kind == "pip":
                    _install_pip(t, log)
                elif kind == "winget":
                    _install_winget(t, log)
                elif kind == "apt":
                    if not _apt([arg], log, gui):
                        raise RuntimeError("apt-get failed")
                if installed(t) or kind in ("winget",):
                    ok += 1
                    break
            except Exception as e:  # noqa: BLE001 — try the next method
                log(f"! {t.name} via {kind}: {e}")
        else:
            fail += 1
            log(f"✘ {t.name} could not be installed")
    return ok, fail


def recommended() -> list[Tool]:
    """Tools that can be installed automatically on this platform."""
    return [t for t in CATALOG if t.installable]
