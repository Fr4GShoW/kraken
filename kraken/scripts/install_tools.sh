#!/usr/bin/env bash
# Kraken AI — install missing tools + create name aliases so /health detects them.
#
# Usage:
#   scripts/install_tools.sh                 # everything (apt step needs sudo)
#   scripts/install_tools.sh --aliases-only  # only (re)create toolbin/ shims
#   scripts/install_tools.sh --no-sudo       # skip apt, do user-level installs
#   scripts/install_tools.sh --apt-only      # only the apt step (run with sudo)
#   scripts/install_tools.sh --dry-run       # print what would happen
#
# Idempotent: tools already present are skipped. Log: logs/install_tools.log

set -uo pipefail

KRAKEN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLBIN="$KRAKEN_DIR/toolbin"
OPT="${KRAKEN_OPT:-$HOME/.local/share/kraken-tools}"
LOG="$KRAKEN_DIR/logs/install_tools.log"
REAL_USER="${SUDO_USER:-$USER}"
REAL_HOME="$(getent passwd "$REAL_USER" | cut -d: -f6)"

MODE="all"; DRY=0
for a in "$@"; do
  case "$a" in
    --aliases-only) MODE="aliases" ;;
    --no-sudo)      MODE="nosudo" ;;
    --apt-only)     MODE="apt" ;;
    --dry-run)      DRY=1 ;;
    -h|--help)      sed -n 2,11p "$0"; exit 0 ;;
  esac
done

mkdir -p "$TOOLBIN" "$OPT" "$(dirname "$LOG")"
# Build in $OPT, not /tmp: /tmp is often a small partition or RAM-backed and
# cargo/go compiles (x8, jaeles) need >1 GB of scratch space.
export TMPDIR="$OPT/.build-tmp"; export GOTMPDIR="$TMPDIR"
mkdir -p "$TMPDIR"; trap 'rm -rf "$TMPDIR"' EXIT
export PATH="$TOOLBIN:$REAL_HOME/.local/bin:$REAL_HOME/go/bin:$REAL_HOME/.cargo/bin:$PATH"
export GEM_HOME="$REAL_HOME/.local/share/gem"; export PATH="$GEM_HOME/bin:$PATH"

OK=(); FAIL=(); SKIP=(); MANUAL=()
log()  { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
run()  { log "+ $*"; [ $DRY -eq 1 ] && return 0; bash -c "$*" >>"$LOG" 2>&1; }
have() { command -v "$1" >/dev/null 2>&1; }

# Run a command as the real (non-root) user, even when the script is under sudo.
asuser() {
  if [ "$(id -u)" -eq 0 ] && [ -n "${SUDO_USER:-}" ]; then
    run "sudo -u $SUDO_USER -H env PATH='$PATH' GEM_HOME='$GEM_HOME' bash -c $(printf %q "$*")"
  else run "$*"; fi
}

# shim NAME 'command…'  -> toolbin/NAME that execs the command with args
shim() {
  local name="$1"; shift
  [ $DRY -eq 1 ] && { log "shim $name -> $*"; return; }
  printf '#!/usr/bin/env bash\nexec %s "$@"\n' "$*" > "$TOOLBIN/$name"
  chmod +x "$TOOLBIN/$name"
  [ -n "${SUDO_USER:-}" ] && chown "$SUDO_USER:" "$TOOLBIN/$name"
}
# alias NAME CANDIDATE... -> shim to first candidate found on PATH
alias_to() {
  local name="$1"; shift
  [ -e "$TOOLBIN/$name" ] && return 0
  have "$name" && return 0
  for c in "$@"; do
    if have "$c"; then shim "$name" "$(command -v "$c")"; log "alias $name -> $c"; return 0; fi
  done
  return 1
}
gh_latest_asset() { # repo regex -> download URL
  curl -fsSL "https://api.github.com/repos/$1/releases/latest" \
    | grep -oE '"browser_download_url": *"[^"]+"' | cut -d'"' -f4 | grep -E "$2" | head -1
}
mark() { # name -> record result by checking detection name
  if have "$1"; then OK+=("$1"); else FAIL+=("$1"); fi
}

# ─────────────────────────────── apt (root) ───────────────────────────────
APT_PKGS=(ghidra python3-pwntools ropper python3-ropgadget hakrawler paramspider
          xsser autorecon dotdotpwn httpie maltego golang-go cargo ruby-dev
          libssl-dev pkg-config build-essential autoconf python3-venv pipx git)

do_apt() {
  local SUDO=""
  if [ "$(id -u)" -ne 0 ]; then
    if sudo -n true 2>/dev/null; then SUDO="sudo -n"
    else
      log "apt step needs root: run  sudo $0 --apt-only  (skipping)"
      SKIP+=("apt:${APT_PKGS[*]}"); return
    fi
  fi
  local need=()
  for p in "${APT_PKGS[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || need+=("$p"); done
  [ ${#need[@]} -eq 0 ] && { log "apt: all packages present"; return; }
  run "$SUDO apt-get update -qq" || true
  if run "DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq ${need[*]}"; then
    log "apt: installed ${need[*]}"
  else
    # retry one by one so one bad package does not block the rest
    for p in "${need[@]}"; do
      run "DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq $p" || FAIL+=("apt:$p")
    done
  fi
}

# ───────────────────────────── user-level installs ─────────────────────────
do_user() {
  # pipx
  if have pipx; then
    have vol    || asuser "pipx install volatility3"
    have scout  || asuser "pipx install scoutsuite"
    have arjun  || true
  else FAIL+=("pipx-missing"); fi

  # ruby gems
  if have gem; then
    have zsteg      || asuser "gem install --no-document zsteg"
    have one_gadget || asuser "gem install --no-document one_gadget"
  fi

  # go
  if have go; then
    have jaeles || asuser "go install github.com/jaeles-project/jaeles@latest"
  else log "go not installed (apt golang-go) — skipping jaeles"; fi

  # cargo
  if have cargo; then
    have x8 || asuser "cargo install x8"
  else log "cargo not installed (apt cargo) — skipping x8"; fi

  # GitHub release binaries
  if ! have pwninit; then
    u=$(gh_latest_asset io12/pwninit '/pwninit$')
    [ -n "$u" ] && asuser "curl -fsSL '$u' -o '$OPT/pwninit' && chmod +x '$OPT/pwninit'" && shim pwninit "$OPT/pwninit"
  fi
  if ! have kube-bench; then
    u=$(gh_latest_asset aquasecurity/kube-bench 'linux_amd64\.tar\.gz$')
    [ -n "$u" ] && asuser "mkdir -p '$OPT/kube-bench' && curl -fsSL '$u' | tar -xz -C '$OPT/kube-bench'" \
      && shim kube-bench "$OPT/kube-bench/kube-bench --config-dir $OPT/kube-bench/cfg"
  fi
  if ! have terrascan; then
    u=$(gh_latest_asset tenable/terrascan 'Linux_x86_64\.tar\.gz$')
    [ -n "$u" ] && asuser "mkdir -p '$OPT/terrascan' && curl -fsSL '$u' | tar -xz -C '$OPT/terrascan'" \
      && shim terrascan "$OPT/terrascan/terrascan"
  fi
  if ! have stegsolve; then
    asuser "curl -fsSL https://github.com/eugenekolo/sec-tools/raw/master/stego/stegsolve/stegsolve/stegsolve.jar -o '$OPT/Stegsolve.jar'" \
      && shim stegsolve "java -jar $OPT/Stegsolve.jar"
  fi

  # git-based tools
  clone() { [ -d "$OPT/$2" ] || asuser "git clone --depth 1 https://github.com/$1 '$OPT/$2'"; }
  if ! have libc-database; then
    clone niklasb/libc-database libc-database && shim libc-database "$OPT/libc-database/find"
  fi
  if ! have jwt-analyzer; then
    clone ticarpi/jwt_tool jwt_tool \
      && asuser "python3 -m venv '$OPT/jwt_tool/.venv' && '$OPT/jwt_tool/.venv/bin/pip' -q install -r '$OPT/jwt_tool/requirements.txt'" \
      && shim jwt-analyzer "$OPT/jwt_tool/.venv/bin/python $OPT/jwt_tool/jwt_tool.py"
  fi
  if ! have graphql-scanner; then
    clone dolevf/graphql-cop graphql-cop \
      && asuser "python3 -m venv '$OPT/graphql-cop/.venv' && '$OPT/graphql-cop/.venv/bin/pip' -q install -r '$OPT/graphql-cop/requirements.txt'" \
      && shim graphql-scanner "$OPT/graphql-cop/.venv/bin/python $OPT/graphql-cop/graphql-cop.py"
  fi
  if ! have docker-bench-security; then
    clone docker/docker-bench-security docker-bench-security \
      && shim docker-bench-security "bash -c 'cd $OPT/docker-bench-security && exec ./docker-bench-security.sh \"\$@\"' _"
  fi
  if ! have hashpump; then
    # bwall/HashPump is gone from GitHub; hash_extender does the same length-extension attack
    clone iagox86/hash_extender hash_extender \
      && asuser "make -C '$OPT/hash_extender' CFLAGS='-std=c99 -D_DEFAULT_SOURCE -Wno-deprecated-declarations'" \
      && shim hashpump "$OPT/hash_extender/hash_extender"
  fi
  if ! have outguess; then
    rm -rf "$OPT/outguess"   # older crorvick fork does not build with modern gcc
    clone resurrecting-open-source-projects/outguess outguess \
      && asuser "cd '$OPT/outguess' && ./autogen.sh >/dev/null && ./configure -q --with-generic-jconfig && make -s" \
      && shim outguess "$OPT/outguess/src/outguess"
  fi
}

# ───────────────────────────── name aliases ────────────────────────────────
do_aliases() {
  # Tools installed into per-user bins (go/cargo/gem) are not on the API
  # server's PATH; give them a shim in toolbin/ (which is).
  for t in jaeles:"$REAL_HOME/go/bin/jaeles" x8:"$REAL_HOME/.cargo/bin/x8" \
           zsteg:"$GEM_HOME/bin/zsteg" one_gadget:"$GEM_HOME/bin/one_gadget"; do
    n="${t%%:*}"; p="${t#*:}"
    [ -x "$p" ] && [ ! -e "$TOOLBIN/$n" ] && { shim "$n" "env GEM_HOME=$GEM_HOME $p"; log "shim $n -> $p"; }
  done
  alias_to metasploit     msfconsole
  alias_to exploit-db     searchsploit exploitdb
  alias_to shodan-cli     shodan
  alias_to censys-cli     censys
  alias_to sleuthkit      fls mmls
  alias_to bulk-extractor bulk_extractor
  alias_to pwntools       pwn
  alias_to ropgadget      ROPgadget
  alias_to one-gadget     one_gadget
  alias_to volatility3    vol
  alias_to volatility     vol vol.py
  alias_to scout-suite    scout
  alias_to ghidra         ghidraRun /usr/share/ghidra/ghidraRun
  alias_to httpie         http
  if ! have hashcat-utils && [ -d /usr/share/hashcat-utils ]; then
    [ $DRY -eq 1 ] || cat > "$TOOLBIN/hashcat-utils" <<'EOF'
#!/usr/bin/env bash
# hashcat-utils dispatcher: hashcat-utils <tool> [args]  (e.g. cap2hccapx)
D=/usr/share/hashcat-utils
[ -z "${1:-}" ] && { ls "$D" | sed 's/\.\(bin\|pl\)$//'; exit 0; }
t="$1"; shift
for f in "$D/$t" "$D/$t.bin" "$D/$t.pl"; do [ -x "$f" ] && exec "$f" "$@"; done
echo "unknown hashcat-utils tool: $t" >&2; exit 1
EOF
    [ $DRY -eq 1 ] || chmod +x "$TOOLBIN/hashcat-utils"; log "alias hashcat-utils -> /usr/share/hashcat-utils"
  fi
}

# ─────────────────────────────────── main ──────────────────────────────────
log "=== install_tools.sh mode=$MODE dry=$DRY user=$REAL_USER ==="
case "$MODE" in
  apt)     do_apt ;;
  aliases) do_aliases ;;
  nosudo)  do_user; do_aliases ;;
  all)     do_apt; do_user; do_aliases ;;
esac

# Things that cannot be scripted sensibly
MANUAL=(postman insomnia falco clair api-schema-analyzer have-i-been-pwned)

CHECK=(ghidra pwntools ropgadget ropper one-gadget libc-database pwninit
       graphql-scanner jwt-analyzer jaeles xsser paramspider hakrawler x8
       volatility3 volatility sleuthkit bulk-extractor stegsolve zsteg outguess
       hashpump hashcat-utils scout-suite terrascan kube-bench docker-bench-security
       autorecon dotdotpwn httpie metasploit exploit-db shodan-cli censys-cli maltego)
for t in "${CHECK[@]}"; do mark "$t"; done

echo
echo "=== RESULT ==="
echo "detected (${#OK[@]}):   ${OK[*]}"
echo "missing  (${#FAIL[@]}):   ${FAIL[*]}"
[ ${#SKIP[@]} -gt 0 ] && echo "skipped: ${SKIP[*]}"
echo "manual (GUI/commercial/service): ${MANUAL[*]}"
echo "log: $LOG"
