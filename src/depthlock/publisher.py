"""Atomic shared-cache publisher and fallback handler for SDDM integration."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from depthlock.cache import acquire_generation_lock, update_current_symlink

DEFAULT_SHARED_CACHE_DIR = Path("/var/cache/depthlock")


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def load_matching_meta(user_current: Path) -> dict[str, object] | None:
    bg_path = user_current / "bg.jpg"
    fg_path = user_current / "fg.png"
    meta_path = user_current / "meta.json"
    if not (bg_path.is_file() and fg_path.is_file() and meta_path.is_file()):
        return None
    try:
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(raw, dict):
        return None
    source = raw.get("source")
    if not isinstance(source, str) or not source.strip():
        return None

    try:
        resolved_current = user_current.resolve()
        bg_sha = _sha256_file(bg_path)
        fg_sha = _sha256_file(fg_path)
    except OSError:
        return None

    if "bg_sha256" in raw and str(raw["bg_sha256"]) != bg_sha:
        return None
    if "fg_sha256" in raw and str(raw["fg_sha256"]) != fg_sha:
        return None

    if "bg_path" in raw and raw["bg_path"]:
        meta_bg = Path(str(raw["bg_path"]))
        if meta_bg.is_file():
            try:
                if _sha256_file(meta_bg) != bg_sha:
                    return None
            except OSError:
                return None
        elif meta_bg.parent.name != resolved_current.name:
            return None

    if "fg_path" in raw and raw["fg_path"]:
        meta_fg = Path(str(raw["fg_path"]))
        if meta_fg.is_file():
            try:
                if _sha256_file(meta_fg) != fg_sha:
                    return None
            except OSError:
                return None
        elif meta_fg.parent.name != resolved_current.name:
            return None

    cache_key = raw.get("cache_key")
    if isinstance(cache_key, str) and cache_key:
        if resolved_current.name != "current" and cache_key != resolved_current.name:
            return None
        source_path = Path(source).expanduser()
        res = raw.get("resolution")
        model = raw.get("model")
        mode = raw.get("mode")
        if (
            source_path.is_file()
            and isinstance(res, str)
            and "x" in res
            and isinstance(model, str)
            and model
            and mode in ("depth", "isnet")
        ):
            try:
                w_str, h_str = res.split("x", 1)
                w = int(w_str)
                h = int(h_str)
                from depthlock.cache import compute_cache_key

                if mode == "depth":
                    near = float(raw.get("near_threshold", 0.035))
                    far = float(raw.get("far_threshold", 0.012))
                    feather = float(raw.get("feather_radius", 0.4))
                    settings = f"mode=depth:near={near:.3f}:far={far:.3f}:feather={feather:.2f}"
                else:
                    settings = "mode=isnet"
                expected_key = compute_cache_key(source_path, w, h, model, settings=settings)
                if expected_key != cache_key:
                    return None
            except (OSError, ValueError, TypeError):
                return None

    return dict(raw)


def is_shared_cache_ready(shared_root: Path) -> bool:
    """Return True if <shared_root>/current contains non-empty bg.jpg and fg.png."""
    current = shared_root / "current"
    bg = current / "bg.jpg"
    fg = current / "fg.png"
    try:
        return (
            bg.is_file()
            and fg.is_file()
            and bg.stat().st_size > 0
            and fg.stat().st_size > 0
        )
    except OSError:
        return False


def _set_shared_permissions(entry_dir: Path) -> None:
    """Set group-readable permissions (0750 dir, 0640 files) without exposing private homes."""
    os.chmod(entry_dir, 0o750)
    for item in entry_dir.iterdir():
        if item.is_file():
            os.chmod(item, 0o640)


def _prune_old_entries(entries_dir: Path, active_name: str, keep: int = 3) -> None:
    """Remove oldest unused entry directories, always preserving active_name."""
    if not entries_dir.is_dir():
        return
    candidates: list[tuple[float, Path]] = []
    for child in entries_dir.iterdir():
        if not child.is_dir() or child.name.startswith(".") or child.name == active_name:
            continue
        try:
            candidates.append((child.stat().st_mtime, child))
        except OSError:
            continue

    candidates.sort(key=lambda item: item[0], reverse=True)
    for _, old_dir in candidates[max(0, keep - 1) :]:
        shutil.rmtree(old_dir, ignore_errors=True)


def publish_pair_to_shared_cache(
    bg_path: Path,
    fg_path: Path,
    shared_root: Path,
    entry_key: str | None = None,
    meta: dict[str, object] | None = None,
    keep_entries: int = 3,
) -> Path:
    """Atomically publish a (bg.jpg, fg.png) pair to <shared_root>/current.

    Never modifies an existing live entry in place and never exposes partial files.
    """
    if not bg_path.is_file() or bg_path.stat().st_size == 0:
        raise FileNotFoundError(f"Background image missing or empty: {bg_path}")
    if not fg_path.is_file() or fg_path.stat().st_size == 0:
        raise FileNotFoundError(f"Foreground image missing or empty: {fg_path}")

    if not entry_key:
        hasher = hashlib.sha256()
        for src in (bg_path, fg_path):
            with src.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    hasher.update(chunk)
        entry_key = hasher.hexdigest()[:32]

    shared_root = shared_root.resolve()
    entries_dir = shared_root / "entries"
    entries_dir.mkdir(parents=True, exist_ok=True)
    target_dir = entries_dir / entry_key

    with acquire_generation_lock(shared_root, blocking=True):
        target_bg = target_dir / "bg.jpg"
        target_fg = target_dir / "fg.png"
        if not (
            target_bg.is_file()
            and target_fg.is_file()
            and target_bg.stat().st_size > 0
            and target_fg.stat().st_size > 0
        ):
            staging_dir = entries_dir / f".staging-{entry_key}-{os.getpid()}"
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            staging_dir.mkdir(parents=True, exist_ok=True)
            try:
                staged_bg = staging_dir / "bg.jpg"
                staged_fg = staging_dir / "fg.png"
                shutil.copy2(bg_path, staged_bg)
                shutil.copy2(fg_path, staged_fg)
                if meta is not None:
                    meta_out = dict(meta)
                    meta_out.setdefault("bg_sha256", _sha256_file(staged_bg))
                    meta_out.setdefault("fg_sha256", _sha256_file(staged_fg))
                    (staging_dir / "meta.json").write_text(
                        json.dumps(meta_out, indent=2) + "\n", encoding="utf-8"
                    )
                if staged_bg.stat().st_size == 0 or staged_fg.stat().st_size == 0:
                    raise RuntimeError("Staged shared-cache files are empty")
                _set_shared_permissions(staging_dir)
                if target_dir.exists():
                    shutil.rmtree(target_dir, ignore_errors=True)
                os.replace(staging_dir, target_dir)
            finally:
                if staging_dir.exists():
                    shutil.rmtree(staging_dir, ignore_errors=True)

        update_current_symlink(shared_root, Path("entries") / entry_key)
        _prune_old_entries(entries_dir, active_name=entry_key, keep=keep_entries)

    return shared_root / "current"


def publish_fallback_wallpaper(
    wallpaper_path: Path,
    shared_root: Path,
    width: int = 1920,
    height: int = 1080,
) -> Path:
    """Publish an ordinary wallpaper with a transparent fg.png when no depth cache exists."""
    if not wallpaper_path.is_file():
        raise FileNotFoundError(f"Fallback wallpaper not found: {wallpaper_path}")

    from PIL import Image
    from depthlock.processor import fit_cover

    shared_root = shared_root.resolve()
    entries_dir = shared_root / "entries"
    entries_dir.mkdir(parents=True, exist_ok=True)

    hasher = hashlib.sha256()
    with wallpaper_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hasher.update(chunk)
    hasher.update(f":fallback:{width}x{height}".encode("utf-8"))
    entry_key = f"fallback-{hasher.hexdigest()[:24]}"
    target_dir = entries_dir / entry_key

    with acquire_generation_lock(shared_root, blocking=True):
        if not (target_dir / "bg.jpg").is_file():
            staging_dir = entries_dir / f".staging-{entry_key}-{os.getpid()}"
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            staging_dir.mkdir(parents=True, exist_ok=True)
            try:
                with Image.open(wallpaper_path) as src:
                    bg = fit_cover(src, width, height)
                staged_bg = staging_dir / "bg.jpg"
                staged_fg = staging_dir / "fg.png"
                bg.save(staged_bg, "JPEG", quality=92)
                Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(
                    staged_fg, "PNG", optimize=False
                )
                (staging_dir / "meta.json").write_text(
                    json.dumps(
                        {
                            "fallback": True,
                            "source": str(wallpaper_path),
                            "bg_sha256": _sha256_file(staged_bg),
                            "fg_sha256": _sha256_file(staged_fg),
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                _set_shared_permissions(staging_dir)
                if target_dir.exists():
                    shutil.rmtree(target_dir, ignore_errors=True)
                os.replace(staging_dir, target_dir)
            finally:
                if staging_dir.exists():
                    shutil.rmtree(staging_dir, ignore_errors=True)

        update_current_symlink(shared_root, Path("entries") / entry_key)
        _prune_old_entries(entries_dir, active_name=entry_key, keep=3)

    return shared_root / "current"


def seed_shared_cache_from_user_cache(user_current: Path, shared_root: Path) -> bool:
    if is_shared_cache_ready(shared_root):
        return False
    bg = user_current / "bg.jpg"
    fg = user_current / "fg.png"
    try:
        if not (bg.is_file() and fg.is_file() and bg.stat().st_size > 0 and fg.stat().st_size > 0):
            return False
    except OSError:
        return False
    meta = load_matching_meta(user_current)
    publish_pair_to_shared_cache(bg, fg, shared_root, meta=meta)
    return True
