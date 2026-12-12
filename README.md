# DepthLock

iOS-style depth-layered lock screen and login screen toolkit for **SDDM (Qt 6)** and **Hyprlock**, paired with a PyQt6 Qt Quick **Control Center**.

DepthLock splits wallpapers into a cropped background layer (`bg.jpg`) and a matte foreground cutout (`fg.png`) using `depth-anything-v2-small.onnx` (or optional `isnet-general-use.onnx`), allowing the clock widget to sit naturally **between** the wallpaper background and the foreground subject.

![DepthLock Wallpaper Page (Dark)](docs/screenshots/wallpaper_dark.png)

## Features

- **Control Center GUI (`depthlock-control-center`)**:
  - **System, Dark, and Light** themes meeting WCAG AA text contrast targets.
  - **Wallpaper Gallery**: folder/recursive scanning, search filter, sort by name/date, selected-state indicator.
  - **Clock Customisation**: searchable system font picker, preset & custom time/date formatters with live examples, position (`X`/`Y`), scale, opacity, font weight, date visibility, and RGBA hex/swatch color pickers.
  - **Login Screen (SDDM Qt6)**: style presets (`Minimal`, `Bold`, `Soft`), dock opacity, corner radius, bottom margin, accent color, widget visibility toggles, and output resolution presets (`Auto`, `1080p`, `1440p`, `4K`, `16:10`, `21:9`, `Custom`) with consistent aspect crop-to-fill.
  - **Effect & Live Slicing**: one-click presets (`Subtle`, `Balanced`, `Strong`), `Advanced` thresholds/extraction controls, foreground alpha mask overlay preview, and sub-100 ms in-memory live slicing in depth mode without re-running ONNX on slider drags.
  - **Lock Screen (Hyprlock)**: generates standalone `~/.config/hypr/depthlock.conf` (no Caelestia dependency) with optional preset `Sync with SDDM`, plus hot-reloading `depthlock-watch` backend selection.
  - **Setup Health Page**: verifies ONNX model SHA-256 hashes, Polkit helper + `key_specs.json`, SDDM theme completeness, Python/Qt6/Hyprlock dependencies, Hyprlock include status, and systemd watcher status.
- **Security & Validation**:
  - Declarative shared schema (`configs/key_specs.json`) shared by GUI state, QML live validation, and the Polkit root helper (`scripts/depthlock-sddm-config`).
  - Root helper enforces whitelist keys, safe font regex, symlink checks, and refuses user-supplied cache or background overrides (`SharedCacheDir`, `BackgroundOverride`, `ForegroundOverride`).

<details>
<summary>More Screenshots (Clock, Login Screen, Lock Screen, Setup, Light Mode)</summary>

| Dark | Light |
|---|---|
| ![Clock Dark](docs/screenshots/clock_dark.png) | ![Wallpaper Light](docs/screenshots/wallpaper_light.png) |
| ![Login Screen Dark](docs/screenshots/login_screen_dark.png) | ![Clock Light](docs/screenshots/clock_light.png) |
| ![Lock Screen Dark](docs/screenshots/lock_screen_dark.png) | ![Setup Dark](docs/screenshots/setup_dark.png) |

</details>

## Dependencies

- **Python**: `>= 3.11`
- **Python packages**: `numpy>=1.26`, `onnxruntime>=1.18`, `pillow>=10.0`, and for the GUI optional extra `[gui]`: `PyQt6>=6.6` (with QtQuick / QtQuick.Controls / QtQuick.Layouts)
- **System tools (optional depending on target)**: `hyprlock`, `sddm` (>= 0.21 Qt6 greeter recommended), `pkexec` (Polkit), `swww` or `hyprpaper` (for wallpaper watcher auto-sync), `curl` or `wget` + `sha256sum`

## Installation

### 1. Clone and install Python package

```bash
git clone <your-repo-url> depthlock
cd depthlock
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install --no-build-isolation ".[gui]"
```

If you install inside a pure isolated venv without system PyQt6 packages, omit `--system-site-packages` (requires Qt6 runtime libraries on the system).

### 2. Download ONNX models

`depth-anything-v2-small.onnx` is required for depth mode (~99 MB). `isnet-general-use.onnx` is optional for foreground cutout mode.

```bash
./scripts/download-model.sh depth
# Optional:
./scripts/download-model.sh isnet
```

### 3. Install SDDM Theme and Polkit Helper (root)

```bash
sudo ./scripts/install-sddm.sh
sudo ./scripts/install-sddm-helper.sh
```

- `install-sddm.sh` copies `sddm/` (including `Components/LoginDockView.qml`) into `/usr/share/sddm/themes/depthlock`, preserves existing `theme.conf.user` customisations, sets up `/var/cache/depthlock`, and backs up `/etc/sddm.conf.d/theme.conf` for rollback.
- `install-sddm-helper.sh` installs `scripts/depthlock-sddm-config`, `configs/key_specs.json` (to `/usr/local/libexec/depthlock-key-specs.json`), the Polkit policy, and `/var/cache/depthlock/entries`.

### 4. Configure Hyprlock and Wallpaper Watcher (user)

Safe non-destructive include install (recommended):

```bash
./scripts/install-hyprlock.sh --include-only --enable-service
```

This creates `~/.config/hypr/depthlock.conf` and inserts `source = ~/.config/hypr/depthlock.conf` into `~/.config/hypr/hyprlock.conf` (after backing up the existing config). Omit `--include-only` only if you want DepthLock's standalone config to replace `~/.config/hypr/hyprlock.conf` (also backed up).

## Usage

- **Launch Control Center**:
  ```bash
  depthlock-control-center
  ```
- **Generate layers via CLI**:
  ```bash
  depthlock-gen /path/to/wallpaper.jpg --no-preview
  depthlock-gen --max-cache-entries 20 /path/to/wallpaper.jpg
  ```
- **Wallpaper watcher daemon**:
  Reads `~/.config/depthlock/watch.json` and hot-reloads on `SIGHUP` or file updates. Backends checked cleanly via CLI/JSON config: `file` (`--wallpaper-file`), `swww`, `hyprpaper`, `caelestia`, or `auto`.

## Troubleshooting

- **"SDDM helper missing" banner or Apply fails with Polkit error**:
  Run `sudo ./scripts/install-sddm-helper.sh` so `/usr/local/libexec/depthlock-sddm-config`, `/usr/local/libexec/depthlock-key-specs.json`, and the Polkit `.policy` file are all present.
- **"Sync with SDDM" is unavailable on Lock Screen page**:
  Custom Qt time/date format strings cannot be mapped unambiguously to `strftime`. Choose one of the preset time and date formats on the Clock page to enable Sync.
- **Model checksum failure on Setup page**:
  Re-run `./scripts/download-model.sh depth` (or click **Re-download** in Control Center -> **Setup**).
- **SDDM test preview locally (no root changes)**:
  ```bash
  sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/depthlock
  ```

## Uninstall / Rollback

- **Restore previous SDDM configuration and remove DepthLock theme**:
  ```bash
  sudo ./scripts/restore-sddm.sh --purge
  sudo rm -f /usr/local/libexec/depthlock-sddm-config \
             /usr/local/libexec/depthlock-key-specs.json \
             /usr/share/polkit-1/actions/org.depthlock.sddm.configure.policy
  ```
- **Restore previous Hyprlock configuration**:
  ```bash
  ./scripts/restore-hyprlock.sh
  systemctl --user disable --now depthlock-watch.service
  ```

## License & Third-Party Notices

DepthLock is licensed under the MIT License ([LICENSE](LICENSE)). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for ONNX model and runtime dependency licenses.
