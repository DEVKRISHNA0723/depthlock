"""Lightweight wallpaper-change watcher for Caelestia + Hyprlock.

Uses stdlib-only imports so idle RAM stays minimal (~15 MB) and spawns
`depthlock.cli` in a short-lived subprocess only when the active wallpaper
changes or the current cache is missing.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import json
import os
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

from depthlock.publisher import (
    DEFAULT_SHARED_CACHE_DIR,
    is_shared_cache_ready,
    publish_fallback_wallpaper,
    publish_pair_to_shared_cache,
)

IN_CLOSE_WRITE = 0x00000008
IN_CREATE = 0x00000100
IN_DELETE = 0x00000200
IN_MOVED_TO = 0x00000080
IN_MASK = IN_CLOSE_WRITE | IN_CREATE | IN_DELETE | IN_MOVED_TO
IN_NONBLOCK = getattr(os, "O_NONBLOCK", 0o4000)
IN_CLOEXEC = getattr(os, "O_CLOEXEC", 0o2000000)


def get_state_dir(explicit: str | Path | None = None) -> Path:
    """Return the Caelestia wallpaper state directory."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_WALLPAPER_STATE")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_state = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg_state).expanduser() if xdg_state else Path.home() / ".local" / "state"
    return (base / "caelestia" / "wallpaper").resolve()


def get_cache_dir(explicit: str | Path | None = None) -> Path:
    """Return the depthlock cache root directory."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return (base / "depthlock").resolve()


def get_shared_cache_dir(explicit: str | Path | None = None) -> Path | None:
    """Return the SDDM-readable shared cache directory if configured or writable."""
    if explicit:
        if str(explicit).lower() in ("none", "off", "disabled"):
            return None
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_SHARED_CACHE_DIR")
    if env_dir:
        if env_dir.lower() in ("none", "off", "disabled"):
            return None
        return Path(env_dir).expanduser().resolve()
    if DEFAULT_SHARED_CACHE_DIR.is_dir() and os.access(DEFAULT_SHARED_CACHE_DIR, os.W_OK | os.X_OK):
        return DEFAULT_SHARED_CACHE_DIR
    return None


def read_active_wallpaper(state_dir: Path) -> Path | None:
    """Read the current wallpaper path from Caelestia state without raising."""
    path_file = state_dir / "path.txt"
    if path_file.is_file():
        try:
            text = path_file.read_text(encoding="utf-8").strip()
            if text:
                candidate = Path(text).expanduser().resolve()
                if candidate.is_file():
                    return candidate
        except OSError:
            pass

    link_file = state_dir / "current"
    if link_file.exists():
        try:
            candidate = link_file.resolve()
            if candidate.is_file():
                return candidate
        except OSError:
            pass

    return None


def _current_cache_ready(cache_root: Path) -> bool:
    current = cache_root / "current"
    bg = current / "bg.jpg"
    fg = current / "fg.png"
    return bg.is_file() and fg.is_file() and bg.stat().st_size > 0 and fg.stat().st_size > 0


def _open_inotify(watch_dir: Path) -> tuple[ctypes.CDLL, int, int] | None:
    """Initialize inotify on watch_dir, or return None if unavailable."""
    libc_name = ctypes.util.find_library("c")
    if not libc_name:
        return None
    try:
        libc = ctypes.CDLL(libc_name, use_errno=True)
        fd = libc.inotify_init1(IN_NONBLOCK | IN_CLOEXEC)
        if fd < 0:
            return None
        wd = libc.inotify_add_watch(fd, os.fsencode(watch_dir), IN_MASK)
        if wd < 0:
            os.close(fd)
            return None
        return libc, fd, wd
    except OSError:
        return None


def _drain_fd(fd: int) -> None:
    while True:
        try:
            chunk = os.read(fd, 4096)
            if not chunk:
                break
        except BlockingIOError:
            break
        except OSError:
            break


def run_generation_subprocess(
    wallpaper_path: Path,
    args: argparse.Namespace,
) -> tuple[bool, dict[str, object]]:
    """Invoke depthlock.cli in a short-lived subprocess so inference RAM is freed on exit."""
    cmd = [
        sys.executable,
        "-m",
        "depthlock.cli",
        str(wallpaper_path),
        "--mode",
        args.mode,
        "--width",
        str(args.width),
        "--height",
        str(args.height),
        "--near-threshold",
        str(args.near_threshold),
        "--far-threshold",
        str(args.far_threshold),
        "--feather",
        str(args.feather),
        "--no-preview",
    ]
    if args.cache_dir:
        cmd.extend(["--cache-dir", str(args.cache_dir)])
    if args.model:
        cmd.extend(["--model", str(args.model)])

    env = os.environ.copy()
    src_dir = str(Path(__file__).resolve().parents[1])
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src_dir}:{existing_pp}" if existing_pp else src_dir

    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()
        return False, {"error": err or f"exit code {proc.returncode}"}

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"raw_output": proc.stdout.strip()}
    return True, payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="depthlock-watch",
        description="Watch Caelestia wallpaper state and update depthlock layers automatically.",
    )
    parser.add_argument("--state-dir", help="Override wallpaper state directory.")
    parser.add_argument("--cache-dir", help="Override depthlock cache directory.")
    parser.add_argument(
        "--shared-cache-dir",
        help="Optional SDDM-readable shared cache directory (default: /var/cache/depthlock if writable).",
    )
    parser.add_argument("--model", help="Override ONNX model path.")
    parser.add_argument("--mode", choices=["depth", "isnet"], default="depth")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--near-threshold", type=float, default=0.035)
    parser.add_argument("--far-threshold", type=float, default=0.012)
    parser.add_argument("--feather", type=float, default=0.4)
    parser.add_argument("--debounce", type=float, default=0.35, help="Debounce window in seconds.")
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=2.0,
        help="Fallback polling interval (seconds) when inotify is unavailable.",
    )
    parser.add_argument("--once", action="store_true", help="Check once and exit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    state_dir = get_state_dir(args.state_dir)
    cache_root = get_cache_dir(args.cache_dir)
    shared_root = get_shared_cache_dir(args.shared_cache_dir)

    stop_requested = False

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    last_wallpaper: Path | None = None

    def sync_once() -> bool:
        nonlocal last_wallpaper
        wall = read_active_wallpaper(state_dir)
        if wall is None:
            return True
        shared_ready = shared_root is None or is_shared_cache_ready(shared_root)
        if wall == last_wallpaper and _current_cache_ready(cache_root) and shared_ready:
            return True

        ok, info = run_generation_subprocess(wall, args)
        if ok:
            last_wallpaper = wall
            shared_published = False
            if shared_root is not None:
                bg_src = Path(str(info.get("bg_path") or (cache_root / "current" / "bg.jpg")))
                fg_src = Path(str(info.get("fg_path") or (cache_root / "current" / "fg.png")))
                entry_key = str(info["cache_key"]) if info.get("cache_key") else None
                try:
                    publish_pair_to_shared_cache(
                        bg_path=bg_src,
                        fg_path=fg_src,
                        shared_root=shared_root,
                        entry_key=entry_key,
                        meta=info,
                    )
                    shared_published = True
                except (OSError, RuntimeError, FileNotFoundError) as exc:
                    print(
                        json.dumps({"event": "shared_publish_error", "wallpaper": str(wall), "detail": str(exc)}),
                        file=sys.stderr,
                        flush=True,
                    )
            print(
                json.dumps(
                    {
                        "event": "synced",
                        "wallpaper": str(wall),
                        "cache_hit": info.get("cache_hit"),
                        "elapsed_seconds": info.get("elapsed_seconds"),
                        "peak_rss_mb": info.get("peak_rss_mb"),
                        "shared_published": shared_published,
                    }
                ),
                flush=True,
            )
        else:
            if shared_root is not None and not is_shared_cache_ready(shared_root):
                try:
                    publish_fallback_wallpaper(wall, shared_root, width=args.width, height=args.height)
                except (OSError, RuntimeError, ValueError) as exc:
                    print(
                        json.dumps({"event": "shared_fallback_error", "wallpaper": str(wall), "detail": str(exc)}),
                        file=sys.stderr,
                        flush=True,
                    )
            print(
                json.dumps({"event": "error", "wallpaper": str(wall), "detail": info.get("error")}),
                file=sys.stderr,
                flush=True,
            )
        return ok

    ok = sync_once()
    if args.once:
        return 0 if ok else 1

    inotify_handle = _open_inotify(state_dir) if state_dir.is_dir() else None
    try:
        while not stop_requested:
            if inotify_handle is not None:
                _, fd, _ = inotify_handle
                ready, _, _ = select.select([fd], [], [], args.poll_interval)
                if ready:
                    _drain_fd(fd)
                    time.sleep(max(0.05, args.debounce))
                    _drain_fd(fd)
                    sync_once()
            else:
                time.sleep(args.poll_interval)
                if state_dir.is_dir():
                    inotify_handle = _open_inotify(state_dir)
                sync_once()
    finally:
        if inotify_handle is not None:
            os.close(inotify_handle[1])

    return 0


if __name__ == "__main__":
    sys.exit(main())
