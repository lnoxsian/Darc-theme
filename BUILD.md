# Building Darc Theme

This guide covers building and installing **Darc Theme** for all supported toolkits and desktops, including generating Mint-Y-style accent color variants.

For the full list of Meson options and upstream notes, see [INSTALL.md](INSTALL.md) and [meson_options.txt](meson_options.txt).

---

## 1. Dependencies

### Build dependencies
- `meson` (>= 0.53.0) and `ninja`
- `sassc` (for `gtk3`, `gtk4`, `cinnamon`, `gnome-shell`)
- `glib-compile-resources` (for `gtk3`, `gtk4`, and `gnome-shell` when `gnome_shell_gresource=true`)
- `inkscape` (for rendering PNG assets from git for `gtk2`, `gtk3`, `gtk4`, `xfwm`)
- `dbus-run-session` (for headless/container Inkscape asset rendering)
- `python3` (for Meson install scripts and `./build-accents.sh`)

#### Quick install by distro
- **Debian / Ubuntu**:
  ```bash
  sudo apt install meson ninja-build sassc inkscape libglib2.0-dev-bin dbus python3
  ```
- **Fedora**:
  ```bash
  sudo dnf install meson ninja-build sassc inkscape glib2-devel dbus-daemon python3
  ```
- **Arch Linux**:
  ```bash
  sudo pacman -S meson ninja sassc inkscape glib2 dbus python
  ```

### Runtime dependencies (on your host, for GTK 2 / `qt5ct`)
- `gnome-themes-extra`
- Murrine GTK 2 engine:
  - Debian / Ubuntu: `gtk2-engines-murrine`
  - Fedora: `gtk-murrine-engine`
  - Arch Linux: `gtk-engine-murrine`

---

## 2. Configure the Build

By default, Meson builds **all supported themes** (`cinnamon`, `gnome-shell`, `gtk2`, `gtk3`, `gtk4`, `metacity`, `plank`, `unity`, `xfwm`) and **all four base variants** (`light`, `darker`, `dark`, `lighter` → `Darc`, `Darc-Darker`, `Darc-Dark`, `Darc-Lighter`) with transparency enabled.

If `gnome-shell` and `cinnamon` are not installed in your build environment, pass `-Dgnome_shell_version` and `-Dcinnamon_version` explicitly:

### Option A: Local user install (`~/.local/share/themes/`)
```bash
meson setup --prefix="$HOME/.local" \
  -Dgnome_shell_version=45 \
  -Dcinnamon_version=5.4 \
  build/
```

### Option B: System-wide install (`/usr/share/themes/`)
```bash
meson setup --prefix=/usr \
  -Dgnome_shell_version=45 \
  -Dcinnamon_version=5.4 \
  build/
```

> **Tip:** To reconfigure an existing `build/` directory later (e.g. changing `--prefix`), run:
> ```bash
> meson configure --prefix="$HOME/.local" build/
> ```
> Available `gnome_shell_version` directories are in `common/gnome-shell/`, and `cinnamon_version` directories are in `common/cinnamon/`.

---

## 3. Compile

### Important: Inkscape `Gio::DBus::Error` in parallel / container builds
When Ninja runs multiple `inkscape` asset-export jobs in parallel, Inkscape instances can race on D-Bus (`org.inkscape.Inkscape`) or fail to reach the host's `DBUS_SESSION_BUS_ADDRESS`, crashing with:

```text
terminate called after throwing an instance of 'Gio::DBus::Error'
Aborted (core dumped)
```

Run the build inside its own D-Bus session and serialize jobs with `-j 1`:

```bash
dbus-run-session -- meson compile -C build/ -j 1
```

---

## 4. Install

### Local install (`~/.local/share/themes/`)
```bash
meson install -C build/
```

Because some toolkits (notably GTK 2) do not always read `~/.local/share/themes/`, symlink the installed themes into `~/.themes/`:

```bash
mkdir -p ~/.themes/
for d in Darc{,-Dark,-Darker,-Lighter}{,-solid}; do
  [ -d ~/.local/share/themes/"$d" ] && ln -sfn ~/.local/share/themes/"$d" ~/.themes/"$d"
done
```

### System-wide install (`/usr/share/themes/`)
If configured with `--prefix=/usr`:

```bash
sudo meson install -C build/
```

### Portable `dist/` folder (4 base variants)
Stage `Darc`, `Darc-Dark`, `Darc-Darker`, and `Darc-Lighter` into a self-contained `dist/` directory:

From an already-built `build/` directory (works regardless of configured `--prefix`):

```bash
rm -rf dist dist-tmp &&
mkdir -p dist &&
DESTDIR="$PWD/dist-tmp" meson install -C build/ &&
find dist-tmp -maxdepth 8 -type d -path "*/share/themes/Darc*" -prune -exec mv -t dist/ {} + &&
rm -rf dist-tmp
```

Or end-to-end from a clean checkout:

```bash
rm -rf build dist dist-tmp &&
meson setup --prefix=/usr -Dgnome_shell_version=45 -Dcinnamon_version=5.4 build/ &&
dbus-run-session -- meson compile -C build/ -j 1 &&
DESTDIR="$PWD/dist-tmp" meson install -C build/ &&
mkdir -p dist &&
mv dist-tmp/usr/share/themes/* dist/ &&
rm -rf dist-tmp
```

### Accent color variants (Mint-Y style)
After building `build/`, generate all 9 Mint-Y accent color variants (`Aqua`, `Blue`, `Green`, `Orange`, `Pink`, `Purple`, `Red`, `Sand`, `Teal`) across all 4 base variants into `dist/`:

```bash
./build-accents.sh
```

Or build only specific accents:

```bash
./build-accents.sh Green Purple Teal
```

Then copy whichever variants you want from `dist/`:

```bash
sudo cp -r dist/* /usr/share/themes/
```

---

## 5. Apply & Uninstall

- **Apply**: Choose `Darc`, `Darc-Darker`, `Darc-Dark`, or `Darc-Lighter` (or any accent variant like `Darc-Dark-Teal`) in your desktop environment's theme settings, or test a single GTK app with:
  ```bash
  GTK_THEME=Darc-Dark <your-gtk-app>
  ```
- **Uninstall (local)**:
  ```bash
  rm -rf ~/.local/share/themes/Darc* ~/.themes/Darc*
  ```
