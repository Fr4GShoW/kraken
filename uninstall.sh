#!/usr/bin/env bash
# Kraken AI — remove autostart, AI-client registrations, launcher and command.
# The repository folder itself is kept.
exec bash "$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)/bin/kraken" uninstall "$@"
