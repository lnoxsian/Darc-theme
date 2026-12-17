#!/usr/bin/env bash
set -euo pipefail

# Build Mint-Y-style accent color variants of Darc into dist/.
# Usage:
#   ./build-accents.sh              # Build all 9 accents (Aqua, Blue, Green, Orange, Pink, Purple, Red, Sand, Teal)
#   ./build-accents.sh Green Purple # Build only specific accents

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 "$SCRIPT_DIR/meson/build-accents.py" "$@"
