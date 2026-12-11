"""Cache key computation, XDG path resolution, and atomic symlink helpers."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import os
from collections.abc import Iterator
from pathlib import Path


class GenerationLockedError(RuntimeError):
    """Raised when another depthlock generation process holds the lock."""


def get_cache_root(explicit: str | Path | None = None) -> Path:
    """Return the root cache directory from argument, env, or XDG_CACHE_HOME."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return (base / "depthlock").resolve()


def get_default_model_path(explicit: str | Path | None = None, mode: str = "depth") -> Path:
    """Resolve the ONNX model path for the requested mode ('depth' or 'isnet')."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_model = os.environ.get("DEPTHLOCK_MODEL")
    if env_model:
        return Path(env_model).expanduser().resolve()

    filename = "depth-anything-v2-small.onnx" if mode == "depth" else "isnet-general-use.onnx"
    repo_model = Path(__file__).resolve().parents[2] / "models" / filename
    if repo_model.is_file():
        return repo_model

    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data).expanduser() if xdg_data else Path.home() / ".local" / "share"
    return (base / "depthlock" / filename).resolve()


def resolve_wallpaper_path(
    explicit: str | Path | None = None,
    state_dir: str | Path | None = None,
) -> Path:
    """Resolve the active wallpaper from CLI argument or Caelestia wallpaper state."""
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Wallpaper not found: {path}")
        return path

    if state_dir:
        base = Path(state_dir).expanduser()
    elif os.environ.get("DEPTHLOCK_WALLPAPER_STATE"):
        base = Path(os.environ["DEPTHLOCK_WALLPAPER_STATE"]).expanduser()
    else:
        xdg_state = os.environ.get("XDG_STATE_HOME")
        state_home = Path(xdg_state).expanduser() if xdg_state else Path.home() / ".local" / "state"
        base = state_home / "caelestia" / "wallpaper"

    path_file = base / "path.txt"
    if path_file.is_file():
        text = path_file.read_text(encoding="utf-8").strip()
        if text:
            path = Path(text).expanduser().resolve()
            if path.is_file():
                return path

    link_file = base / "current"
    if link_file.exists():
        path = link_file.resolve()
        if path.is_file():
            return path

    raise FileNotFoundError(f"Could not resolve active wallpaper from {base}")


def compute_cache_key(
    wall_path: Path,
    width: int,
    height: int,
    model_name: str,
    settings: str = "",
) -> str:
    """Compute SHA-256 key from wallpaper bytes, target size, model, and settings."""
    hasher = hashlib.sha256()
    with wall_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hasher.update(chunk)
    hasher.update(f":{width}x{height}:{model_name}:{settings}".encode("utf-8"))
    return hasher.hexdigest()


def update_current_symlink(cache_root: Path, target_dir: Path) -> None:
    """Atomically point <cache_root>/current to target_dir."""
    cache_root.mkdir(parents=True, exist_ok=True)
    current_link = cache_root / "current"
    tmp_link = cache_root / f".current.{os.getpid()}.tmp"
    if tmp_link.exists() or tmp_link.is_symlink():
        tmp_link.unlink()
    tmp_link.symlink_to(target_dir)
    os.replace(tmp_link, current_link)


@contextlib.contextmanager
def acquire_generation_lock(cache_root: Path, blocking: bool = True) -> Iterator[None]:
    """Acquire an exclusive flock on <cache_root>/.depthlock.lock."""
    cache_root.mkdir(parents=True, exist_ok=True)
    lock_path = cache_root / ".depthlock.lock"
    flags = fcntl.LOCK_EX if blocking else (fcntl.LOCK_EX | fcntl.LOCK_NB)
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        try:
            fcntl.flock(lock_file.fileno(), flags)
        except BlockingIOError as exc:
            raise GenerationLockedError(
                f"Another depthlock generation process is active (lock: {lock_path})"
            ) from exc
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
