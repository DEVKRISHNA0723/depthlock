# Third-Party Notices

DepthLock source code is licensed under the MIT License (see [LICENSE](LICENSE)). Users who download models or install runtime dependencies are responsible for complying with each third-party component's license.

## Bundled / Downloaded ONNX Models

DepthLock does not redistribute ONNX model weights in Git; `scripts/download-model.sh` fetches them from upstream mirrors on demand.

| Artifact | Upstream Project | Mirror URL | SHA-256 | License | Status |
|---|---|---|---|---|---|
| `depth-anything-v2-small.onnx` | [Depth-Anything/Depth-Anything-V2](https://github.com/DepthAnything/Depth-Anything-V2) (Small variant) | `https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx` | `afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c` | Apache-2.0 (Small variant only; Base/Large/Giant are CC-BY-NC-4.0 and are not used) | Verified |
| `isnet-general-use.onnx` | [xuebinqin/DIS](https://github.com/xuebinqin/DIS) via [danielgatis/rembg](https://github.com/danielgatis/rembg) | `https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx` | `60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a` | Code & evaluation metrics: Apache-2.0; DIS5K dataset is non-commercial; standalone commercial status of pre-trained weights unclear | **VERIFY** |

## Runtime Dependencies

| Component | Purpose | Typical Upstream License |
|---|---|---|
| `onnxruntime` | ONNX model inference | MIT |
| `numpy` | Array processing and depth slicing | BSD-3-Clause |
| `Pillow` | Image loading, scaling, compositing, mask previews | HPND (MIT-CMU style) |
| `PyQt6` (optional `[gui]` extra) | DepthLock Control Center GUI and Qt Quick views | GPL-3.0 (or Riverbank commercial) |
| Qt 6 / QtQuick / SDDM | Lock/login theme rendering (`sddm/Main.qml`) | LGPL-3.0 / GPL-2.0+ |
| Hyprlock / Hyprland | Wayland lock screen compositor integration | BSD-3-Clause |
