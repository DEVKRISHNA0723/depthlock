# Models

Model weights (`*.onnx`) are excluded from Git tracking.

Download and verify both models (or a specific one: `depth` or `isnet`) using:

```bash
./scripts/download-model.sh [all|depth|isnet]
```

## 1. `depth-anything-v2-small.onnx` (Primary — Depth Mode)

- **Upstream**: [depth-anything/Depth-Anything-V2-Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small) (Apache-2.0 License)
- **ONNX Distribution**: [onnx-community/depth-anything-v2-small](https://huggingface.co/onnx-community/depth-anything-v2-small) (`onnx/model.onnx`, ~94.5 MiB)
- **SHA-256**: `afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c`

## 2. `isnet-general-use.onnx` (Optional — Salient Subject Mode)

- **Upstream**: [xuebinqin/DIS](https://github.com/xuebinqin/DIS) (Apache-2.0 License)
- **ONNX Distribution**: [danielgatis/rembg](https://github.com/danielgatis/rembg/releases/tag/v0.0.0) (~170.4 MiB)
- **MD5**: `fc16ebd8b0c10d971d3513d564d01e29`
- **SHA-256**: `60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a`
