from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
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

VALID_BACKENDS = ("auto", "file", "swww", "hyprpaper", "caelestia")


@dataclass
class WatchSettings:
    backend: str = "auto"
    wallpaper_file: str = ""
    mode: str = "depth"
    width: int = 1920
    height: int = 1080
    near_threshold: float = 0.035
    far_threshold: float = 0.012
    feather: float = 0.4
    max_cache_entries: int = 20
    publish_shared: bool = False
    model: str = ""


def get_watch_config_path(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_path = os.environ.get("DEPTHLOCK_WATCH_CONFIG")
    if env_path:
        return Path(env_path).expanduser().resolve()
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config).expanduser() if xdg_config else Path.home() / ".config"
    return (base / "depthlock" / "watch.json").resolve()


def get_state_dir(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_WALLPAPER_STATE")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_state = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg_state).expanduser() if xdg_state else Path.home() / ".local" / "state"
    return (base / "caelestia" / "wallpaper").resolve()


def get_cache_dir(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return (base / "depthlock").resolve()


def get_shared_cache_dir(
    explicit: str | Path | None = None,
    publish_shared_pref: bool | None = None,
) -> Path | None:
    if explicit:
        if str(explicit).lower() in ("none", "off", "disabled"):
            return None
        return Path(explicit).expanduser().resolve()
    if publish_shared_pref is True:
        env_dir = os.environ.get("DEPTHLOCK_SHARED_CACHE_DIR")
        if env_dir and env_dir.lower() not in ("none", "off", "disabled"):
            return Path(env_dir).expanduser().resolve()
        if DEFAULT_SHARED_CACHE_DIR.is_dir() and os.access(DEFAULT_SHARED_CACHE_DIR, os.W_OK | os.X_OK):
            return DEFAULT_SHARED_CACHE_DIR
        return None
    if publish_shared_pref is False:
        return None
    env_dir = os.environ.get("DEPTHLOCK_SHARED_CACHE_DIR")
    if env_dir:
        if env_dir.lower() in ("none", "off", "disabled"):
            return None
        return Path(env_dir).expanduser().resolve()
    if DEFAULT_SHARED_CACHE_DIR.is_dir() and os.access(DEFAULT_SHARED_CACHE_DIR, os.W_OK | os.X_OK):
        return DEFAULT_SHARED_CACHE_DIR
    return None


def load_watch_settings(args: argparse.Namespace, config_path: Path) -> tuple[WatchSettings, bool | None]:
    settings = WatchSettings(
        backend=args.backend if args.backend in VALID_BACKENDS else "auto",
        wallpaper_file=str(args.wallpaper_file or ""),
        mode=args.mode,
        width=args.width,
        height=args.height,
        near_threshold=args.near_threshold,
        far_threshold=args.far_threshold,
        feather=args.feather,
        max_cache_entries=args.max_cache_entries,
        model=str(args.model or ""),
    )
    publish_pref: bool | None = None
    if config_path.is_file():
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = None
        if isinstance(raw, dict):
            backend = raw.get("backend")
            if isinstance(backend, str) and backend in VALID_BACKENDS:
                settings.backend = backend
            wf = raw.get("wallpaper_file")
            if isinstance(wf, str):
                settings.wallpaper_file = wf
            mode = raw.get("mode")
            if mode in ("depth", "isnet"):
                settings.mode = mode
            for int_key, attr, lo, hi in (
                ("width", "width", 640, 7680),
                ("height", "height", 480, 4320),
                ("max_cache_entries", "max_cache_entries", 1, 500),
            ):
                val = raw.get(int_key)
                if isinstance(val, int) and not isinstance(val, bool):
                    setattr(settings, attr, max(lo, min(hi, val)))
            for float_key, attr, lo, hi in (
                ("near_threshold", "near_threshold", 0.0, 1.0),
                ("far_threshold", "far_threshold", 0.0, 1.0),
                ("feather", "feather", 0.0, 10.0),
            ):
                val_f = raw.get(float_key)
                if not isinstance(val_f, bool) and isinstance(val_f, (int, float)):
                    setattr(settings, attr, max(lo, min(hi, float(val_f))))
            pub = raw.get("publish_shared")
            if isinstance(pub, bool):
                settings.publish_shared = pub
                publish_pref = pub
            mdl = raw.get("model")
            if isinstance(mdl, str):
                settings.model = mdl
    return settings, publish_pref


def read_caelestia_wallpaper(state_dir: Path) -> Path | None:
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


def read_active_wallpaper(state_dir: Path) -> Path | None:
    return read_caelestia_wallpaper(state_dir)


def parse_swww_query_output(stdout: str) -> Path | None:
    for line in stdout.splitlines():
        if "image:" in line:
            candidate_str = line.split("image:", 1)[1].strip()
            if candidate_str:
                try:
                    candidate = Path(candidate_str).expanduser().resolve()
                    if candidate.is_file():
                        return candidate
                except OSError:
                    continue
    return None


def query_swww_wallpaper() -> Path | None:
    if not shutil.which("swww"):
        return None
    try:
        proc = subprocess.run(["swww", "query"], capture_output=True, text=True, timeout=2.0, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return parse_swww_query_output(proc.stdout)


def parse_hyprpaper_output(stdout: str) -> Path | None:
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if "=" in stripped:
            candidate_str = stripped.split("=", 1)[1].strip()
        elif "," in stripped:
            candidate_str = stripped.split(",", 1)[1].strip()
        else:
            candidate_str = stripped
        if candidate_str:
            try:
                candidate = Path(candidate_str).expanduser().resolve()
                if candidate.is_file():
                    return candidate
            except OSError:
                continue
    return None


def query_hyprpaper_wallpaper() -> Path | None:
    if not shutil.which("hyprctl"):
        return None
    try:
        proc = subprocess.run(
            ["hyprctl", "hyprpaper", "listactive"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return parse_hyprpaper_output(proc.stdout)


def resolve_wallpaper_for_backend(
    backend: str,
    wallpaper_file: str,
    state_dir: Path,
) -> Path | None:
    def _from_file() -> Path | None:
        if not wallpaper_file:
            return None
        try:
            p = Path(wallpaper_file).expanduser().resolve()
            return p if p.is_file() else None
        except OSError:
            return None

    if backend == "file":
        return _from_file()
    if backend == "swww":
        return query_swww_wallpaper()
    if backend == "hyprpaper":
        return query_hyprpaper_wallpaper()
    if backend == "caelestia":
        return read_caelestia_wallpaper(state_dir)

    for probe in (_from_file, query_swww_wallpaper, query_hyprpaper_wallpaper, lambda: read_caelestia_wallpaper(state_dir)):
        found = probe()
        if found is not None:
            return found
    return None


def _current_cache_ready(cache_root: Path) -> bool:
    current = cache_root / "current"
    bg = current / "bg.jpg"
    fg = current / "fg.png"
    return bg.is_file() and fg.is_file() and bg.stat().st_size > 0 and fg.stat().st_size > 0


def _open_inotify(watch_dirs: list[Path]) -> tuple[ctypes.CDLL, int, list[int]] | None:
    libc_name = ctypes.util.find_library("c")
    if not libc_name:
        return None
    try:
        libc = ctypes.CDLL(libc_name, use_errno=True)
        fd = libc.inotify_init1(IN_NONBLOCK | IN_CLOEXEC)
        if fd < 0:
            return None
        wds: list[int] = []
        for watch_dir in watch_dirs:
            if watch_dir.is_dir():
                wd = libc.inotify_add_watch(fd, os.fsencode(watch_dir), IN_MASK)
                if wd >= 0:
                    wds.append(wd)
        if not wds:
            os.close(fd)
            return None
        return libc, fd, wds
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
    settings: WatchSettings,
    cache_dir: str | None = None,
) -> tuple[bool, dict[str, object]]:
    cmd = [
        sys.executable,
        "-m",
        "depthlock.cli",
        str(wallpaper_path),
        "--mode",
        settings.mode,
        "--width",
        str(settings.width),
        "--height",
        str(settings.height),
        "--near-threshold",
        str(settings.near_threshold),
        "--far-threshold",
        str(settings.far_threshold),
        "--feather",
        str(settings.feather),
        "--max-cache-entries",
        str(settings.max_cache_entries),
        "--no-preview",
    ]
    if cache_dir:
        cmd.extend(["--cache-dir", str(cache_dir)])
    if settings.model:
        cmd.extend(["--model", str(settings.model)])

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
        description="Watch wallpaper changes and update depthlock layers automatically.",
    )
    parser.add_argument("--config", help="Override watch.json config file path.")
    parser.add_argument("--backend", choices=list(VALID_BACKENDS), default="auto")
    parser.add_argument("--wallpaper-file", help="Explicit wallpaper file path to watch.")
    parser.add_argument("--state-dir", help="Override wallpaper state directory.")
    parser.add_argument("--cache-dir", help="Override depthlock cache directory.")
    parser.add_argument(
        "--shared-cache-dir",
        help="Optional SDDM-readable shared cache directory (or 'none' to disable).",
    )
    parser.add_argument("--model", help="Override ONNX model path.")
    parser.add_argument("--mode", choices=["depth", "isnet"], default="depth")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--near-threshold", type=float, default=0.035)
    parser.add_argument("--far-threshold", type=float, default=0.012)
    parser.add_argument("--feather", type=float, default=0.4)
    parser.add_argument("--max-cache-entries", type=int, default=20)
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

    config_path = get_watch_config_path(args.config)
    state_dir = get_state_dir(args.state_dir)
    cache_root = get_cache_dir(args.cache_dir)

    stop_requested = False
    reload_requested = True

    def _handle_stop(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True

    def _handle_reload(_signum: int, _frame: object) -> None:
        nonlocal reload_requested
        reload_requested = True

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, _handle_reload)

    last_wallpaper: Path | None = None
    last_wallpaper_mtime: float | None = None
    last_config_mtime: float | None = None
    last_settings_sig: str = ""
    settings, publish_pref = load_watch_settings(args, config_path)
    shared_root = get_shared_cache_dir(args.shared_cache_dir, publish_pref)

    def _refresh_config_if_needed() -> None:
        nonlocal reload_requested, last_config_mtime, settings, shared_root, last_settings_sig
        current_mtime: float | None = None
        if config_path.is_file():
            try:
                current_mtime = config_path.stat().st_mtime
            except OSError:
                current_mtime = None
        if reload_requested or current_mtime != last_config_mtime:
            reload_requested = False
            last_config_mtime = current_mtime
            settings, publish_pref = load_watch_settings(args, config_path)
            shared_root = get_shared_cache_dir(args.shared_cache_dir, publish_pref)

    def sync_once() -> bool:
        nonlocal last_wallpaper, last_wallpaper_mtime, last_settings_sig
        _refresh_config_if_needed()
        wall = resolve_wallpaper_for_backend(settings.backend, settings.wallpaper_file, state_dir)
        if wall is None:
            return True
        try:
            wall_mtime = wall.stat().st_mtime
        except OSError:
            wall_mtime = None
        settings_sig = (
            f"{settings.mode}:{settings.width}x{settings.height}:"
            f"{settings.near_threshold}:{settings.far_threshold}:{settings.feather}:{settings.model}"
        )
        shared_ready = shared_root is None or is_shared_cache_ready(shared_root)
        if (
            wall == last_wallpaper
            and wall_mtime == last_wallpaper_mtime
            and settings_sig == last_settings_sig
            and _current_cache_ready(cache_root)
            and shared_ready
        ):
            return True

        ok, info = run_generation_subprocess(wall, settings, cache_dir=args.cache_dir)
        if ok:
            last_wallpaper = wall
            last_wallpaper_mtime = wall_mtime
            last_settings_sig = settings_sig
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
                        "backend": settings.backend,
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
                    publish_fallback_wallpaper(wall, shared_root, width=settings.width, height=settings.height)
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

    watch_dirs = [state_dir, config_path.parent]
    if settings.wallpaper_file:
        watch_dirs.append(Path(settings.wallpaper_file).expanduser().parent)
    inotify_handle = _open_inotify(watch_dirs)
    try:
        while not stop_requested:
            if reload_requested:
                sync_once()
            if inotify_handle is not None and settings.backend in ("auto", "caelestia", "file"):
                _, fd, _ = inotify_handle
                ready, _, _ = select.select([fd], [], [], args.poll_interval)
                if ready:
                    _drain_fd(fd)
                    time.sleep(max(0.05, args.debounce))
                    _drain_fd(fd)
                sync_once()
            else:
                time.sleep(args.poll_interval)
                sync_once()
    finally:
        if inotify_handle is not None:
            os.close(inotify_handle[1])

    return 0


if __name__ == "__main__":
    sys.exit(main())
