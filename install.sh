#!/usr/bin/env bash
# Kept for Omarchy checkouts (`bash install.sh`) and for the game's updater, which runs install.sh from each new
# release on Linux: install-linux.sh does the work, on Omarchy and every other distribution.
set -euo pipefail
exec bash "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/install-linux.sh" "$@"
