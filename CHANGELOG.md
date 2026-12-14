# Changelog

All notable changes to DepthLock are documented in this file.

## [0.2.0] - Unreleased

### Added
- Shared declarative key schema (`configs/key_specs.json`) used simultaneously by GUI state (`state.py`), QML validation, Polkit root helper (`scripts/depthlock-sddm-config`), and drift-detection tests, enforcing strict range checks, safe font regex validation, and permanently forbidding `SharedCacheDir`, `BackgroundOverride`, and `ForegroundOverride`.
- Reconciled SDDM startup state (`theme.conf` + `theme.conf.user`) and separate UI preferences persistence (`~/.config/depthlock/ui.json`) so UI changes never dirty SDDM settings.
- LRU cache pruning (`--max-cache-entries`, `DEPTHLOCK_MAX_CACHE_ENTRIES`, default `20`, Settings UI slider) protecting active `current` symlink targets.
- Minimal redesigned Control Center built on a unified WCAG AA token sheet (`ThemeTokens.qml`) supporting System, Dark, and Light themes, centered layout, reset controls, transient toast feedback, persistent unsaved-changes footer state, missing-helper banner with copyable command, and a responsive collapsible right-hand live preview panel.
- Expanded SDDM customisation options: `ClockScale`, `ClockOpacity`, `ClockFontWeight`, `DateVisible`, `DockOpacity`, `DockRadius`, `DockBottomMargin`, `ShowUserSelector`, `ShowSessionSelector`, `ShowPowerButtons`, `ShowPasswordToggle`, one-click style presets (`Minimal`, `Bold`, `Soft`), and output resolution presets (`Auto`, `1080p`, `1440p`, `4K`, `16:10`, `21:9`, `Custom`) with consistent aspect crop-to-fill and clock clamping across Preview and `sddm/Main.qml`.
- Live depth slicing (`depth_preview.npy` + `LiveSliceImageProvider`) for sub-100 ms interactive depth previewing without re-running ONNX on slider drags (automatically disabled with explanatory note when using `isnet`).
- Dedicated `Lock Screen` Control Center page generating standalone `~/.config/hypr/depthlock.conf` (removing Caelestia dependencies) with optional preset `Sync with SDDM` mode, `--include-only` safe installation/restore in `install-hyprlock.sh`, and hot-reloading `depthlock-watch` (`watch.json`, `SIGHUP`, backends: `--wallpaper-file`, `swww`, `hyprpaper`, `caelestia`, `auto`, plus opt-in `/var/cache/depthlock` publishing).
- Dedicated `Setup` health-check page verifying ONNX model SHA-256 hashes, Polkit helper & `key_specs.json`, SDDM theme completeness, Python/Qt6 dependencies, Hyprlock include status, and systemd user watcher service.
- Gallery search filtering, name/date sorting, recursive scanning, selected badge, and empty-state guidance; Clock searchable font picker, live preset/custom time and date formatters, and custom QML RGBA swatch color picker; Effect simple presets (`Subtle`, `Balanced`, `Strong`), `Advanced` expander, force regeneration, and foreground alpha mask preview.
- Release documentation: `THIRD_PARTY_NOTICES.md`, updated `README.md`, `.github/ISSUE_TEMPLATE/`, and `docs/RELEASE_CHECKLIST.md`.

### Changed
- Bumped project version from `0.1.0` to `0.2.0` across `pyproject.toml`, Python packages, and QML defaults.
- Added `[project.optional-dependencies] gui = ["PyQt6>=6.6"]` and removed hardcoded developer user/repo paths from `depthlock-control-center`, desktop entry, `depthlock-watch.service`, and `install-hyprlock.sh`.
- Split Control Center `Appearance` into `Clock` and `Login Screen` pages and expanded sidebar navigation to `Wallpaper`, `Clock`, `Login Screen`, `Effect`, `Lock Screen`, `Preview`, `Setup`, `Settings`.

### Fixed
- `scripts/install-sddm.sh` now copies `Components/LoginDockView.qml` and preserves user overrides in `theme.conf.user` across upgrades.
- `segmentation.py` releases ONNX InferenceSession objects in `try/finally` and normalizes pixels with a fixed `255.0` divisor.
- `scripts/install-sddm-helper.sh` installs `depthlock-key-specs.json` as `0644` and sets up `${DESTDIR}/var/cache/depthlock/entries` cleanly under test/package roots.
- GUI tests configure `QQuickStyle.setStyle("Fusion")` once at module initialization.

## [0.1.0] - Initial Release
- Depth-layered wallpaper splitting via `depth-anything-v2-small.onnx` and `isnet-general-use.onnx`.
- CLI (`depthlock-gen`, `depthlock-watch`), Hyprlock config integration, SDDM Qt6 theme with Polkit helper, and initial Control Center.
