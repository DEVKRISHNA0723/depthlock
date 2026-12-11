# Architecture

## Overview

`depthlock` decouples AI foreground extraction from lock-screen clock rendering:

1. **Offline Layer Generation (`depthlock-gen`)**:
   - Reads the active wallpaper (from an explicit CLI path or Caelestia's `path.txt` / `current` state).
   - Center-crops and scales the image to `1920x1080` using Lanczos resampling (`bg.jpg`).
   - Runs CPU-only ONNX inference in either:
     - **`depth` mode** (`depth-anything-v2-small.onnx`, aspect-preserving `924x518` input): computes a relative inverse-depth map (`1.0` = nearest, `0.0` = farthest) and applies configurable `near_threshold` / `far_threshold` smoothstep slicing + Gaussian feathering.
     - **`isnet` mode** (`isnet-general-use.onnx`, `1024x1024` input): extracts a salient-object alpha matte.
   - Unloads the ONNX session immediately after inference (0 MB idle RAM).
   - Saves a transparent RGBA cutout (`fg.png`) and updates `~/.cache/depthlock/current` atomically.
   - Caches outputs by SHA-256 of `(wallpaper bytes + resolution + model + processing settings)`.

2. **Real-Time Lock Screen Compositing (Hyprlock)**:
   - Hyprlock (`>= 0.9.8`) supports `zindex` on `label` and `image` widgets:
     - `zindex = 0`: `bg.jpg`
     - `zindex = 1`: Dynamic `$TIME` and date `label` widgets
     - `zindex = 2`: Transparent `fg.png` `image` widget (`1920x1080`, `rounding = 0`, `border_size = 0`)
     - `zindex = 3`: `input-field` and status indicators
