#!/usr/bin/env bash
set -euo pipefail

# Build the 4 base (default blue) Darc theme variants into dist/.
# Builds: Darc, Darc-Darker, Darc-Dark, Darc-Lighter

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/build"
DIST_DIR="$SCRIPT_DIR/dist"

if [ ! -f "$BUILD_DIR/build.ninja" ]; then
    meson setup --prefix=/usr \
        -Dgnome_shell_version=45 \
        -Dcinnamon_version=5.4 \
        "$BUILD_DIR" "$SCRIPT_DIR"
fi

dbus-run-session -- meson compile -C "$BUILD_DIR" -j 1

STAGE_DIR="$(mktemp -d -t darc-base-XXXXXX)"
trap 'rm -rf "$STAGE_DIR"' EXIT

DESTDIR="$STAGE_DIR" meson install -C "$BUILD_DIR"

mkdir -p "$DIST_DIR"
for theme_path in "$STAGE_DIR"/usr/share/themes/*; do
    theme_name="$(basename "$theme_path")"
    rm -rf "$DIST_DIR/$theme_name"
    mv "$theme_path" "$DIST_DIR/$theme_name"
done

echo "Base themes built into $DIST_DIR/ (Darc, Darc-Darker, Darc-Dark, Darc-Lighter)"
