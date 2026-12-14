# DepthLock v0.2.0 Pre-Release Manual Verification Checklist

Automated unit/GUI/installer checks in `tests/` were executed under `DEPTHLOCK_TEST_MODE=1` with temporary `HOME` and `DESTDIR` overrides and an isolated `venv`. Because automated CI/agent runs cannot safely alter `/usr`, `/etc`, `/var`, real `~/.config/hypr`, or invoke `sudo`/`pkexec`, complete the items below manually in a VM or on a TTY before creating the `v0.2.0` release tag.

## 1. Real Privilege & System Installation

- [ ] Run `sudo ./scripts/install-sddm.sh` on a target machine (with and without an existing `/usr/share/sddm/themes/depthlock/theme.conf.user`) and confirm `Components/LoginDockView.qml` is installed and `theme.conf.user` is preserved.
- [ ] Run `sudo ./scripts/install-sddm-helper.sh` and verify file ownership/permissions:
  - `/usr/local/libexec/depthlock-sddm-config` (`root:root`, `0755`)
  - `/usr/local/libexec/depthlock-key-specs.json` (`root:root`, `0644`, `"schema_version": 1`)
  - `/usr/share/polkit-1/actions/org.depthlock.sddm.configure.policy` (`root:root`, `0644`)
  - `/var/cache/depthlock` and `/var/cache/depthlock/entries` (`<user>:sddm`, `2750`)
- [ ] Run `depthlock-control-center` without `DEPTHLOCK_TEST_MODE` and click **Apply** on an SDDM setting; confirm the real `pkexec` authentication dialog appears and updates `/usr/share/sddm/themes/depthlock/theme.conf.user` and `/var/cache/depthlock/current/{bg.jpg,fg.png}`.

## 2. Real SDDM Greeter & Login Session

- [ ] Switch to a TTY / restart SDDM (or log out) and verify `sddm-greeter-qt6` displays the background layer, clock behind foreground cutout, translucent login dock, user selector, session selector, power buttons, and password reveal toggle cleanly on the target monitor aspect ratio.
- [ ] Verify non-16:9 displays (e.g., 16:10 or 21:9) crop-to-fill cleanly without black bars or distorted foreground alignment.
- [ ] Verify real PAM authentication, wrong-password shake/error feedback, and Caps Lock warning inside the real SDDM greeter.
- [ ] Verify multi-session switching and Reboot/Power Off actions work as expected.

## 3. Real Hyprlock & Wallpaper Watcher Integration

- [ ] Run `./scripts/install-hyprlock.sh --include-only --enable-service` on a real user environment and verify `~/.config/hypr/depthlock.conf` and `~/.config/hypr/hyprlock.conf` (`source = ~/.config/hypr/depthlock.conf`).
- [ ] Lock the Wayland session with `hyprlock` and confirm clock placement, background (`~/.cache/depthlock/current/bg.jpg`), foreground (`~/.cache/depthlock/current/fg.png`), password input ring, and Caps Lock indicator work properly.
- [ ] Verify `systemctl --user status depthlock-watch.service` is active and updates layers automatically when changing wallpaper via real `swww` (`swww img ...`) and/or `hyprpaper` (`hyprctl hyprpaper listactive`).
- [ ] Enable **Publish to shared SDDM cache** on the Lock Screen page and confirm changing the desktop wallpaper updates `/var/cache/depthlock/current/`.

## 4. Network Model Download & Setup Page Actions

- [ ] Open Control Center -> **Setup** page with missing models and test clicking **Download** for `depth-anything-v2-small.onnx` (and optionally `isnet-general-use.onnx`) over a real network connection to confirm `scripts/download-model.sh` downloads and passes SHA-256 verification.
- [ ] Confirm **Enable & Start** button for `depthlock-watch.service` activates the user systemd service.

## 5. Rollback / Uninstall Verification

- [ ] Run `./scripts/restore-hyprlock.sh` and confirm original `~/.config/hypr/hyprlock.conf` is restored intact.
- [ ] Run `sudo ./scripts/restore-sddm.sh --purge` and verify original `/etc/sddm.conf.d/theme.conf` is restored and `/usr/share/sddm/themes/depthlock` is removed.

## 6. Real Display, Integrated AMD GPU & Interactive UI Polish Checks

- [ ] Launch `DEPTHLOCK_PERF=1 depthlock-control-center` in a live Wayland session on the target integrated AMD graphics laptop and verify smooth interactive clock dragging (`handler_ms` < 1 ms, `reslice_calls=0`, `state_writes=0` during drag moves) and Effect slider dragging (`nearThreshold`, `farThreshold`, `featherRadius`).
- [ ] Verify `MinimalSlider` handle grab-offset, track click, hover highlight, mouse wheel scrolling, and keyboard arrow navigation interactively with a real mouse/touchpad.
- [ ] Verify the side Live Preview panel `Hide` / `Show preview` corner toggle and `Full preview` navigation at 1120 px, 1240x740, and 1440+ px window sizes.
- [ ] Verify `Clock` page date and time format dropdowns show live local date/time strings in your system locale.

## 7. Legal / License Confirmation Before Public Release

- [ ] Review [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md): verify whether you want to keep `isnet-general-use.onnx` (`xuebinqin/DIS` / `rembg`, pre-trained weights commercial status marked **VERIFY**) in `download-model.sh` or document any additional caveat for commercial redistributors.
