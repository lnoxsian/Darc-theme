#!/usr/bin/env python3
"""Build Mint-Y-style accent color variants of Darc-theme into dist/."""

import argparse
import colorsys
import glob
import os
import re
import shutil
import struct
import subprocess
import tempfile
import time
import zlib

try:
    from PIL import Image
except ImportError:
    Image = None

ACCENTS = {
    "Aqua": "#1f9ede",
    "Blue": "#0c75de",
    "Green": "#35a854",
    "Orange": "#ff7139",
    "Pink": "#e54980",
    "Purple": "#8c5dd9",
    "Red": "#e83b3f",
    "Sand": "#c5a07c",
    "Teal": "#199ca8",
}

BASE_ACCENT = "#5294e2"
# All blue accent/highlight hex colors across Cinnamon, GNOME Shell, GTK 2/3/4,
# Metacity, Unity, and XFCE (xfwm4).
BASE_BLUE_KEYS = (
    "#5294e2",  # primary accent (selected_bg_color, link_color, active/checked assets)
    "#4dadd4",  # $suggested_color / Libadwaita .accent
    "#4080fb",  # Cinnamon & GNOME Shell light checkbox gradient
    "#398dd3",  # Cinnamon & GNOME Shell corner-ripple
    "#398cd3",  # Cinnamon & GNOME Shell corner-ripple
    "#3580e4",  # gnome-shell-start.svg primary blue
    "#c0e3ff",  # light accent highlight (GTK3/4, XFWM4, Unity, Metacity)
    "#b2cdf1",  # gnome-shell-start.svg light stop
    "#8abfdd",  # gnome-shell-start.svg mid-light stop
    "#c5dcf7",  # gnome-shell-start.svg brightest stop
    "#006098",  # gnome-shell key-shift uppercase dark accent
    "#66a1dc",  # gtk-2.0 assets.svg clip rect
)
TEXT_EXTS = (".scss", ".svg", ".rc", ".xml", ".css")
TEXT_NAMES = ("gtkrc", "themerc")


def png_has_blue(path: str) -> bool:
    """Return True if an 8-bit RGB/RGBA PNG contains noticeable blue-accent pixels."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    pos = 8
    idat = bytearray()
    w = h = ctype = bitd = 0
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype_b = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype_b == b"IHDR":
            w, h, bitd, ctype = struct.unpack(">IIBB", chunk[:10])
        elif ctype_b == b"IDAT":
            idat.extend(chunk)
        elif ctype_b == b"IEND":
            break
    if bitd != 8 or ctype not in (2, 6):
        return True
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    prev = bytearray(stride)
    idx = 0
    for _ in range(h):
        filt = raw[idx]
        idx += 1
        row = bytearray(raw[idx : idx + stride])
        idx += stride
        if filt == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        for x in range(0, stride, bpp):
            r, g, b = row[x], row[x + 1], row[x + 2]
            a = row[x + 3] if bpp == 4 else 255
            if a > 20 and b > r + 25 and b > g + 10:
                return True
        prev = row
    return False


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix_hex(hex_a: str, hex_b: str, weight_b: float) -> str:
    """Linearly blend hex_a toward hex_b by weight_b (0.0 .. 1.0)."""
    ra, ga, ba = hex_to_rgb(hex_a)
    rb, gb, bb = hex_to_rgb(hex_b)
    r = round(ra * (1.0 - weight_b) + rb * weight_b)
    g = round(ga * (1.0 - weight_b) + gb * weight_b)
    b = round(ba * (1.0 - weight_b) + bb * weight_b)
    return f"#{r:02x}{g:02x}{b:02x}"


def build_color_map(hex_color: str) -> dict[str, str]:
    """Map every base blue accent/highlight hex to its target accent equivalent."""
    light_highlight = mix_hex(hex_color, "#ffffff", 0.65)
    return {
        "#5294e2": hex_color,
        "#4dadd4": hex_color,
        "#4080fb": hex_color,
        "#398dd3": hex_color,
        "#398cd3": hex_color,
        "#3580e4": hex_color,
        "#c0e3ff": light_highlight,
        "#b2cdf1": mix_hex(hex_color, "#ffffff", 0.55),
        "#8abfdd": mix_hex(hex_color, "#ffffff", 0.45),
        "#c5dcf7": mix_hex(hex_color, "#ffffff", 0.70),
        "#006098": mix_hex(hex_color, "#000000", 0.35),
        "#66a1dc": mix_hex(hex_color, "#ffffff", 0.15),
    }


BLUE_HEX_RE = re.compile("|".join(re.escape(k) for k in BASE_BLUE_KEYS), re.IGNORECASE)


def replace_colors(text: str, color_map: dict[str, str]) -> str:
    return BLUE_HEX_RE.sub(lambda m: color_map[m.group(0).lower()], text)


def recolor_png(src_bytes: bytes, dst_path: str, target_hex: str) -> None:
    """Shift blue accent pixels in a static PNG (e.g. thumbnails) to target_hex."""
    if Image is None:
        return
    import io
    im = Image.open(io.BytesIO(src_bytes)).convert("RGBA")
    tr, tg, tb = hex_to_rgb(target_hex)
    th, ts, _ = colorsys.rgb_to_hls(tr / 255.0, tg / 255.0, tb / 255.0)
    px = im.load()
    w, h = im.size
    changed = False
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 20 and b > r + 25 and b > g + 10:
                _, pl, ps = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
                nr, ng, nb = colorsys.hls_to_rgb(th, pl, min(1.0, ps * (ts / 0.71) if ts > 0 else 0.0))
                px[x, y] = (round(nr * 255), round(ng * 255), round(nb * 255), a)
                changed = True
    if changed:
        im.save(dst_path, "PNG")


def find_accent_pngs(build_dir: str) -> set[str]:
    accent_rel = set()
    for p in glob.glob(os.path.join(build_dir, "common", "**", "*.png"), recursive=True):
        if png_has_blue(p):
            accent_rel.add(os.path.relpath(p, build_dir))
    return accent_rel


def run(cmd: list[str], cwd: str | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Darc accent variants into dist/")
    parser.add_argument("accents", nargs="*", default=list(ACCENTS.keys()),
                        help=f"Accent names (default: all: {', '.join(ACCENTS)})")
    args = parser.parse_args()

    for name in args.accents:
        if name not in ACCENTS:
            raise SystemExit(f"Unknown accent '{name}'. Choose from: {', '.join(ACCENTS)}")

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    base_build = os.path.join(repo_root, "build")
    dist_dir = os.path.join(repo_root, "dist")
    os.makedirs(dist_dir, exist_ok=True)

    if not os.path.isdir(base_build):
        raise SystemExit("Base build/ directory not found. Run meson setup + compile first.")

    accent_pngs = find_accent_pngs(base_build)
    all_base_pngs = {
        os.path.relpath(p, base_build)
        for p in glob.glob(os.path.join(base_build, "common", "**", "*.png"), recursive=True)
    }
    static_pngs = all_base_pngs - accent_pngs
    print(f"Cached {len(static_pngs)} non-accent PNGs; will re-render {len(accent_pngs)} accent PNGs per color.")

    with tempfile.TemporaryDirectory(prefix="darc-accents-") as tmp:
        src_dir = os.path.join(tmp, "src")
        build_dir = os.path.join(tmp, "build")
        os.makedirs(src_dir)

        for item in ("common", "meson", "meson.build", "meson_options.txt"):
            src_path = os.path.join(repo_root, item)
            dst_path = os.path.join(src_dir, item)
            if os.path.isdir(src_path):
                shutil.copytree(src_path, dst_path, symlinks=True)
            else:
                shutil.copy2(src_path, dst_path)

        # Snapshot original text files containing any base blue accent/highlight
        accent_files: dict[str, str] = {}
        static_accent_pngs: dict[str, bytes] = {}
        for root, _, files in os.walk(os.path.join(src_dir, "common")):
            for fn in files:
                p = os.path.join(root, fn)
                if os.path.islink(p):
                    continue
                if fn.endswith(TEXT_EXTS) or fn in TEXT_NAMES:
                    with open(p, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    if BLUE_HEX_RE.search(content):
                        accent_files[p] = content
                elif fn.endswith(".png") and png_has_blue(p):
                    with open(p, "rb") as f:
                        static_accent_pngs[p] = f.read()

        with open(os.path.join(src_dir, "meson.build"), "r", encoding="utf-8") as f:
            orig_meson_build = f.read()

        run([
            "meson", "setup", "--prefix=/usr",
            "-Dgnome_shell_version=45", "-Dcinnamon_version=5.4",
            build_dir, src_dir,
        ])

        # Pre-seed non-accent PNGs into build_dir so Ninja skips them
        now = time.time() + 10
        for rel in static_pngs:
            dst = os.path.join(build_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(base_build, rel), dst)
            os.utime(dst, (now, now))

        for name in args.accents:
            hex_color = ACCENTS[name]
            print(f"\n=== Building {name} ({hex_color}) ===", flush=True)

            # Update variant names in meson.build
            mb = orig_meson_build
            for base_v in ("Darc", "Darc-Darker", "Darc-Dark", "Darc-Lighter"):
                mb = mb.replace(f"'{base_v}'", f"'{base_v}-{name}'")
                mb = mb.replace(f"'{base_v}-solid'", f"'{base_v}-{name}-solid'")
            with open(os.path.join(src_dir, "meson.build"), "w", encoding="utf-8") as f:
                f.write(mb)

            # Update accent and highlight colors in source files
            color_map = build_color_map(hex_color)
            for p, orig in accent_files.items():
                with open(p, "w", encoding="utf-8") as f:
                    f.write(replace_colors(orig, color_map))

            # Recolor static source PNGs (e.g. Cinnamon/GTK3/Metacity thumbnails)
            for p, orig_bytes in static_accent_pngs.items():
                recolor_png(orig_bytes, p, hex_color)

            # Remove previous accent PNGs so Ninja re-renders them for this accent
            for rel in accent_pngs:
                target = os.path.join(build_dir, rel)
                if os.path.exists(target):
                    os.remove(target)

            # Touch static PNGs slightly into the future so modified SVGs don't trigger re-render
            future = time.time() + 5
            for rel in static_pngs:
                dst = os.path.join(build_dir, rel)
                if os.path.exists(dst):
                    os.utime(dst, (future, future))

            run(["dbus-run-session", "--", "meson", "compile", "-C", build_dir, "-j", "1"])

            stage_dir = os.path.join(tmp, f"stage-{name}")
            env = os.environ.copy()
            env["DESTDIR"] = stage_dir
            run(["meson", "install", "-C", build_dir], env=env)

            themes_root = os.path.join(stage_dir, "usr", "share", "themes")
            for theme_name in os.listdir(themes_root):
                dst_theme = os.path.join(dist_dir, theme_name)
                if os.path.exists(dst_theme):
                    shutil.rmtree(dst_theme)
                shutil.move(os.path.join(themes_root, theme_name), dst_theme)
            shutil.rmtree(stage_dir, ignore_errors=True)

    print("\nAll requested accent variants built into dist/!")


if __name__ == "__main__":
    main()
