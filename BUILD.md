# Building Arc Theme

This guide covers building and installing Arc Theme for all supported toolkits and desktops, including building inside a Distrobox container.

For the full list of Meson options and upstream notes, see [INSTALL.md](INSTALL.md) and [meson_options.txt](meson_options.txt).

---

## 1. Dependencies

### Build dependencies
- `meson` (>= 0.53.0) and `ninja`
- `sassc` (required for `gtk3`, `gtk4`, `cinnamon`, `gnome-shell`)
- `glib-compile-resources` (`libglib2.0-dev-bin` on Debian/Ubuntu, `glib2-devel` on Fedora, `glib2` on Arch) (required for `gtk3`, `gtk4`, and `gnome-shell` when `gnome_shell_gresource=true`)
- `inkscape` (required when building from git for `gtk2`, `gtk3`, `gtk4`, `xfwm`)

### Runtime dependencies (on your host, for GTK 2)
- `gnome-themes-extra`
- Murrine GTK 2 engine (`gtk2-engines-murrine` on Debian/Ubuntu, `gtk-engine-murrine` on Arch, `gtk-murrine-engine` on Fedora)

---

## 2. Configure the Build

By default, Meson builds **all supported themes** (`cinnamon`, `gnome-shell`, `gtk2`, `gtk3`, `gtk4`, `metacity`, `plank`, `unity`, `xfwm`) and **all four variants** (`light`, `darker`, `dark`, `lighter`) with transparency enabled.

If you are building inside a container (like Distrobox) where `gnome-shell` and `cinnamon` are not installed, you **must** pass `-Dgnome_shell_version` and `-Dcinnamon_version` explicitly (otherwise `meson setup` will fail to auto-detect them):

### Option A: Local user install (recommended for testing)
Installs into `~/.local/share/themes/` without modifying system directories:

```bash
meson setup --prefix="$HOME/.local" \
  -Dgnome_shell_version=45 \
  -Dcinnamon_version=5.4 \
  build/
```

### Option B: System-wide install
Installs into `/usr/share/themes/`:

```bash
meson setup --prefix=/usr \
  -Dgnome_shell_version=45 \
  -Dcinnamon_version=5.4 \
  build/
```

> **Tip:** To reconfigure an existing `build/` directory later (for example, switching prefix from `/usr` to `$HOME/.local`), run:
> ```bash
> meson configure --prefix="$HOME/.local" build/
> ```
> Available `gnome_shell_version` directories are in `common/gnome-shell/`, and `cinnamon_version` directories are in `common/cinnamon/`.

---

## 3. Compile

### Important: Inkscape `Gio::DBus::Error` in Distrobox / parallel builds
When Ninja runs multiple `inkscape` asset-export jobs in parallel, Inkscape instances can race on D-Bus (`org.inkscape.Inkscape`) or fail to reach the host's `DBUS_SESSION_BUS_ADDRESS` inside a container, crashing with:

```text
terminate called after throwing an instance of 'Gio::DBus::Error'
Aborted (core dumped)
```

To avoid this, run the build inside its own D-Bus session and serialize jobs with `-j 1`:

```bash
dbus-run-session -- meson compile -C build/ -j 1
```

If you are inside a Distrobox container (e.g. `distboxdeb`):

```bash
distrobox enter distboxdeb -- bash -lc 'dbus-run-session -- meson compile -C build/ -j 1'
```

---

## 4. Install

### Local install (`~/.local/share/themes/`)
Run inside your build environment:

```bash
meson install -C build/
```

Because some toolkits (notably GTK 2) do not always read `~/.local/share/themes/`, symlink the installed themes into `~/.themes/` on your host:

```bash
mkdir -p ~/.themes/
for d in Arc{,-Dark,-Darker,-Lighter}{,-solid}; do
  [ -d ~/.local/share/themes/"$d" ] && ln -sfn ~/.local/share/themes/"$d" ~/.themes/"$d"
done
```

### System-wide install (`/usr/share/themes/`)
If configured with `--prefix=/usr`, run on your host after compilation finishes:

```bash
sudo meson install -C build/
```

### Portable `dist/` folder (all 4 variants)
To stage all four theme variants (`Arc`, `Arc-Dark`, `Arc-Darker`, `Arc-Lighter`) cleanly into a self-contained `dist/` directory:

From an already-built `build/` directory (works regardless of configured `--prefix`):

```bash
distrobox enter distboxdeb -- bash -lc '
  rm -rf dist dist-tmp &&
  mkdir -p dist &&
  DESTDIR="$PWD/dist-tmp" meson install -C build/ &&
  find dist-tmp -maxdepth 8 -type d -path "*/share/themes/Arc*" -exec mv -t dist/ {} + &&
  rm -rf dist-tmp
'
```

Or end-to-end from a clean checkout:

```bash
distrobox enter distboxdeb -- bash -lc '
  rm -rf build dist dist-tmp &&
  meson setup --prefix=/usr -Dgnome_shell_version=45 -Dcinnamon_version=5.4 build/ &&
  dbus-run-session -- meson compile -C build/ -j 1 &&
  DESTDIR="$PWD/dist-tmp" meson install -C build/ &&
  mkdir -p dist &&
  mv dist-tmp/usr/share/themes/* dist/ &&
  rm -rf dist-tmp
'
```

---

## 5. Apply & Uninstall

- **Apply**: Choose `Arc`, `Arc-Darker`, `Arc-Dark`, or `Arc-Lighter` in your desktop environment's theme settings, or test a single GTK app with:
  ```bash
  GTK_THEME=Arc-Dark <your-gtk-app>
  ```
- **Uninstall (local)**:
  ```bash
  rm -rf ~/.local/share/themes/Arc{,-Dark,-Darker,-Lighter}{,-solid} ~/.themes/Arc{,-Dark,-Darker,-Lighter}{,-solid}
  ```
