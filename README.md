# depthlock

iOS-style depth effect lock screen layer generator for **Hyprland + Hyprlock**.

`depthlock` separates a wallpaper into a clean `1920x1080` background (`bg.jpg`) and a transparent RGBA foreground subject (`fg.png`) using CPU-only ONNX inference. Hyprlock (`>= 0.9.8`) renders the dynamic `$TIME` clock between the background and foreground layers using `zindex`, so the clock updates in real time without re-running AI inference.

## Processing Modes

1. **`depth` (default — Depth Anything V2 Small ONNX, ~94.5 MiB)**:
   Monocular relative depth estimation (`depth-anything-v2-small.onnx`). Best for **landscape, architecture, anime scenery, and multi-plane wallpapers** (e.g., foreground tree branches, houses, hills).
   Default (`v3_full_treeline` profile): `--near-threshold 0.035 --far-threshold 0.012 --feather 0.4`.
2. **`isnet` (optional — ISNet General Use ONNX, ~170.4 MiB)**:
   Salient-object segmentation (`isnet-general-use.onnx`). Best for **portraits, characters, animals, or isolated objects**.

## Hardware & Software Requirements

- **OS**: Linux (tested on EndeavourOS / Arch Linux with Hyprland)
- **Lock Screen**: `hyprlock >= 0.9.8` (supports `zindex` on `label` and `image` widgets)
- **CPU / RAM**: x86_64 CPU with AVX2 (tested on AMD Ryzen 5 7520U), ~600 MB peak RAM during `depth` inference (~15 MB idle for `depthlock-watch`; model is unloaded immediately after processing)
- **Dependencies**:
  - Python >= 3.11
  - `python-onnxruntime-cpu`
  - `python-numpy`
  - `python-pillow`

## Installation (Arch / EndeavourOS)

1. Install system dependencies:

```bash
sudo pacman -S --needed python-onnxruntime-cpu python-numpy python-pillow
```

2. Download and verify the ONNX models (`depth`, `isnet`, or `all`):

```bash
./scripts/download-model.sh depth
```

## Usage

### Manual Layer Generation

Generate depth layers for the active Caelestia wallpaper (`v3_full_treeline` defaults):

```bash
PYTHONPATH=src python3 -m depthlock.cli --no-preview
```

Adjust near/far depth thresholds and feathering for a specific wallpaper:

```bash
PYTHONPATH=src python3 -m depthlock.cli /path/to/wallpaper.jpg \
  --mode depth --near-threshold 0.035 --far-threshold 0.012 --feather 0.4 \
  --force --diagnostics-dir previews/debug_depth/wall_name
```

Use optional ISNet salient-object mode:

```bash
PYTHONPATH=src python3 -m depthlock.cli /path/to/portrait.jpg --mode isnet --force
```

### Hyprlock Integration & Wallpaper-Change Automation

1. Preview what the installer will change (no files modified):

```bash
./scripts/install-hyprlock.sh --dry-run --enable-service
```

2. Back up your existing `~/.config/hypr/hyprlock.conf`, install the depth-layered config, and enable the `depthlock-watch` systemd user service:

```bash
./scripts/install-hyprlock.sh --enable-service
```

3. Restore your previous Hyprlock config at any time:

```bash
./scripts/restore-hyprlock.sh
```

`depthlock-watch` uses Linux `inotify` on `~/.local/state/caelestia/wallpaper/` (0% CPU and ~15 MB RAM when idle) and spawns `depthlock.cli` in a short-lived subprocess only when the wallpaper changes and is not already in the SHA-256 cache.

### Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DEPTHLOCK_MODEL` | `./models/<mode-model>.onnx` or `$XDG_DATA_HOME/depthlock/<mode-model>.onnx` | Override ONNX model path |
| `DEPTHLOCK_CACHE_DIR` | `$XDG_CACHE_HOME/depthlock` (`~/.cache/depthlock`) | Output cache directory |
| `DEPTHLOCK_WALLPAPER_STATE` | `$XDG_STATE_HOME/caelestia/wallpaper` | Directory containing `path.txt` / `current` |

## Testing

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Model Attribution & Licensing

- **Project Code**: MIT License ([LICENSE](LICENSE))
- **Depth Anything V2 Small**: [depth-anything/Depth-Anything-V2-Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small) (Apache-2.0), ONNX export from [onnx-community/depth-anything-v2-small](https://huggingface.co/onnx-community/depth-anything-v2-small).
- **ISNet General Use**: [xuebinqin/DIS](https://github.com/xuebinqin/DIS) (Apache-2.0), ONNX export from [danielgatis/rembg](https://github.com/danielgatis/rembg/releases/tag/v0.0.0).
# depthlock
