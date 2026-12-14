"""CLI entrypoint for depthlock-gen."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from depthlock.cache import (
    GenerationLockedError,
    get_cache_root,
    get_default_model_path,
    resolve_wallpaper_path,
)
from depthlock.depth import (
    DEFAULT_FAR_THRESHOLD,
    DEFAULT_FEATHER_RADIUS,
    DEFAULT_NEAR_THRESHOLD,
)
from depthlock.processor import DEFAULT_HEIGHT, DEFAULT_WIDTH, generate_layers


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="depthlock-gen",
        description="Generate depth-layered wallpaper assets (bg.jpg + fg.png) for Hyprlock.",
    )
    parser.add_argument(
        "wallpaper",
        nargs="?",
        help="Optional wallpaper image path (defaults to active Caelestia wallpaper).",
    )
    parser.add_argument(
        "--mode",
        choices=["depth", "isnet"],
        default="depth",
        help="Extraction mode: 'depth' (Depth Anything V2 Small) or 'isnet' (salient subject).",
    )
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="Target width (default: 1920).")
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT, help="Target height (default: 1080).")
    parser.add_argument(
        "--near-threshold",
        type=float,
        default=DEFAULT_NEAR_THRESHOLD,
        help=f"Normalized depth >= this is fully foreground in depth mode (default: {DEFAULT_NEAR_THRESHOLD}).",
    )
    parser.add_argument(
        "--far-threshold",
        type=float,
        default=DEFAULT_FAR_THRESHOLD,
        help=f"Normalized depth <= this is fully background in depth mode (default: {DEFAULT_FAR_THRESHOLD}).",
    )
    parser.add_argument(
        "--feather",
        type=float,
        default=DEFAULT_FEATHER_RADIUS,
        help=f"Gaussian edge feather radius in pixels for depth mode (default: {DEFAULT_FEATHER_RADIUS}).",
    )
    parser.add_argument("--model", help="Path to ONNX model.")
    parser.add_argument("--cache-dir", help="Override depthlock cache directory.")
    parser.add_argument("--preview-out", help="Optional extra path to copy preview.jpg.")
    parser.add_argument("--diagnostics-dir", help="Optional directory to save full diagnostic images.")
    parser.add_argument("--force", action="store_true", help="Regenerate layers even if cached.")
    parser.add_argument("--no-preview", action="store_true", help="Skip generating preview.jpg.")
    parser.add_argument(
        "--no-wait",
        action="store_true",
        help="Exit immediately if another depthlock generation process is already running.",
    )
    parser.add_argument(
        "--max-cache-entries",
        type=int,
        default=None,
        help="Maximum cached wallpaper entries to retain via LRU pruning.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        wall_path = resolve_wallpaper_path(args.wallpaper)
        model_path = get_default_model_path(args.model, mode=args.mode)
        cache_root = get_cache_root(args.cache_dir)
        preview_copy = Path(args.preview_out).expanduser().resolve() if args.preview_out else None
        diag_dir = Path(args.diagnostics_dir).expanduser().resolve() if args.diagnostics_dir else None

        result = generate_layers(
            wallpaper_path=wall_path,
            model_path=model_path,
            cache_root=cache_root,
            mode=args.mode,
            width=args.width,
            height=args.height,
            near_threshold=args.near_threshold,
            far_threshold=args.far_threshold,
            feather_radius=args.feather,
            force=args.force,
            make_preview=not args.no_preview,
            preview_copy_path=preview_copy,
            diagnostics_dir=diag_dir,
            lock_blocking=not args.no_wait,
            max_cache_entries=args.max_cache_entries,
        )
    except GenerationLockedError as exc:
        print(json.dumps({"skipped": True, "reason": str(exc)}, indent=2))
        return 0
    except (FileNotFoundError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
