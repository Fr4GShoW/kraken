#!/usr/bin/env bash
# Kraken AI — remove autostart, AI-client registrations, launcher and command.
# The folder itself is kept.
exec "$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)/bin/kraken" uninstall "$@"
