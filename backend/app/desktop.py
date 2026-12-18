"""Portable Windows desktop lifecycle for OxNetLab.

Starts a loopback FastAPI/uvicorn server, waits for health, opens a native
WebView window (Edge WebView2) on /monitor, and shuts everything down when
the window closes. No installer, no console, no orphan processes.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

from app.paths import ensure_user_data_dir, is_frozen, user_data_dir

logger = logging.getLogger(__name__)

PREFERRED_PORT = 17300
MUTEX_NAME = "Local\\OxNetLab.SingleInstance"
ERROR_ALREADY_EXISTS = 183
WINDOW_STATE_NAME = "window.json"
INSTANCE_NAME = "instance.json"
HEALTH_WAIT_SECONDS = 25.0

# Win32 message box constants
_MB_ICONERROR = 0x10
_MB_ICONINFORMATION = 0x40


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="OxNetLab", add_help=True)
    parser.add_argument("--lab", action="store_true", help="Disable Monitor Mode (allow configuration changes)")
    parser.add_argument("--port", type=int, default=0, help="Preferred loopback port (0 = auto)")
    parser.add_argument("--start-fullscreen", action="store_true", help="Open the window in fullscreen")
    parser.add_argument(
        "--no-window",
        action="store_true",
        help="Run the backend only (used by packaging validation; Ctrl+C or SIGTERM to stop)",
    )
    parser.add_argument("--host", default="127.0.0.1", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def bootstrap_env(args: argparse.Namespace) -> None:
    """Set process environment before FastAPI/config are imported by callers.

    ``main()`` calls this first. Tests may call it in isolation.
    """
    data = ensure_user_data_dir()
    os.environ.setdefault("OXNET_HOST", "127.0.0.1")
    if args.host and args.host not in {"127.0.0.1", "localhost"}:
        # Desktop always binds loopback; LAN exposure is not offered here.
        logger.warning("Ignoring non-loopback host %s; binding 127.0.0.1", args.host)
    os.environ["OXNET_HOST"] = "127.0.0.1"
    os.environ.setdefault("OXNET_DB_PATH", str(data / "oxnetlab.db"))
    os.environ.setdefault("OXNET_USER_DATA", str(data))
    os.environ.setdefault("OXNET_LOG_FILE", str(data / "logs" / "oxnetlab.log"))
    os.environ["OXNET_SERVE_FRONTEND"] = "1"
    if args.lab:
        os.environ["OXNET_MONITOR_MODE"] = "0"
    else:
        os.environ.setdefault("OXNET_MONITOR_MODE", "1")


def find_free_port(preferred: int, span: int = 30, host: str = "127.0.0.1") -> int:
    start = preferred if preferred > 0 else PREFERRED_PORT
    for candidate in range(start, start + span):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, candidate))
                return candidate
            except OSError:
                continue
    raise RuntimeError(f"No free loopback port in range {start}-{start + span - 1}")


class SingleInstance:
    """Named mutex so a second launch does not start another backend."""

    def __init__(self, name: str = MUTEX_NAME) -> None:
        self.name = name
        self.handle = None

    def acquire(self) -> bool:
        if sys.platform != "win32":
            return True
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, self.name)
        last_error = kernel32.GetLastError()
        self.handle = handle
        if not handle:
            return False
        return last_error != ERROR_ALREADY_EXISTS

    def release(self) -> None:
        if self.handle and sys.platform == "win32":
            ctypes.windll.kernel32.CloseHandle(self.handle)
            self.handle = None


def show_message(title: str, message: str, error: bool = False) -> None:
    if sys.platform == "win32":
        flags = _MB_ICONERROR if error else _MB_ICONINFORMATION
        ctypes.windll.user32.MessageBoxW(None, message, title, flags)
        return
    stream = sys.stderr if error else sys.stdout
    print(f"{title}: {message}", file=stream)


def wait_for_health(port: int, timeout: float = HEALTH_WAIT_SECONDS) -> dict | None:
    url = f"http://127.0.0.1:{port}/api/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:
                if response.status == 200:
                    body = json.loads(response.read().decode("utf-8"))
                    if body.get("database_ok"):
                        return body
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            time.sleep(0.25)
            continue
        time.sleep(0.25)
    return None


def load_window_state() -> dict:
    path = user_data_dir() / WINDOW_STATE_NAME
    try:
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        logger.debug("Could not restore window state")
    return {}


def save_window_state(payload: dict) -> None:
    path = user_data_dir() / WINDOW_STATE_NAME
    try:
        ensure_user_data_dir()
        path.write_text(json.dumps(payload), encoding="utf-8")
    except OSError:
        logger.debug("Could not persist window state")


def write_instance(port: int, pid: int) -> None:
    path = user_data_dir() / INSTANCE_NAME
    try:
        ensure_user_data_dir()
        path.write_text(json.dumps({"pid": pid, "port": port, "ts": time.time()}), encoding="utf-8")
    except OSError:
        logger.debug("Could not write instance file")


def clear_instance() -> None:
    path = user_data_dir() / INSTANCE_NAME
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _start_uvicorn(host: str, port: int):
    """Import and start uvicorn only after bootstrap_env has run."""
    import uvicorn

    from app.main import app

    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
        ws="websockets",
        lifespan="on",
        log_config=None,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="oxnetlab-uvicorn", daemon=True)
    thread.start()
    return server, thread


def _stop_uvicorn(server, thread: threading.Thread, timeout: float = 8.0) -> None:
    try:
        server.should_exit = True
        server.force_exit = True
    except Exception:  # noqa: BLE001
        logger.debug("uvicorn stop flag failed", exc_info=True)
    thread.join(timeout=timeout)


def _open_webview(url: str, start_fullscreen: bool) -> None:
    import webview

    state = load_window_state()
    width = int(state.get("width") or 1400)
    height = int(state.get("height") or 900)
    x = state.get("x")
    y = state.get("y")

    holder: list = []

    class Bridge:
        def toggle_fullscreen(self) -> bool:
            window = holder[0] if holder else None
            if window is None:
                return False
            window.toggle_fullscreen()
            return True

    window = webview.create_window(
        "OxNetLab",
        url,
        width=max(1024, width),
        height=max(640, height),
        x=x,
        y=y,
        min_size=(1024, 640),
        background_color="#0b0f14",
        js_api=Bridge(),
        text_select=True,
        fullscreen=start_fullscreen,
    )
    holder.append(window)

    def on_closing() -> None:
        try:
            save_window_state(
                {
                    "width": getattr(window, "width", width),
                    "height": getattr(window, "height", height),
                    "x": getattr(window, "x", None),
                    "y": getattr(window, "y", None),
                }
            )
        except Exception:  # noqa: BLE001
            logger.debug("window state capture failed", exc_info=True)

    try:
        window.events.closing += on_closing
    except Exception:  # noqa: BLE001
        pass

    logger.info("Opening native window")
    # Let pywebview pick Edge Chromium on Windows; an explicit gui= can
    # return immediately when that backend is unavailable.
    webview.start(debug=False)


def _ensure_stdio() -> None:
    """Windowed (console-less) builds have sys.stdout/stderr = None."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def main(argv: list[str] | None = None) -> int:
    _ensure_stdio()
    args = parse_args(argv)
    bootstrap_env(args)

    lock = SingleInstance()
    if not lock.acquire():
        if args.no_window:
            print("OxNetLab already running", file=sys.stderr)
            return 0
        show_message(
            "OxNetLab",
            "OxNetLab já está em execução.\nFeche a janela existente antes de abrir outra instância.",
            error=False,
        )
        return 0

    server = None
    thread = None
    exit_code = 0
    try:
        preferred = args.port if args.port > 0 else int(os.getenv("OXNET_PORT") or PREFERRED_PORT)
        try:
            port = find_free_port(preferred)
        except RuntimeError as exc:
            show_message("OxNetLab", str(exc), error=True)
            return 1
        os.environ["OXNET_PORT"] = str(port)

        from app.logging_config import configure_logging

        configure_logging()
        logger.info("Starting OxNetLab desktop on 127.0.0.1:%s (frozen=%s)", port, is_frozen())

        server, thread = _start_uvicorn("127.0.0.1", port)
        logger.info("Waiting for backend health on 127.0.0.1:%s", port)
        health = wait_for_health(port)
        if health is None:
            logger.error("Backend health check timed out")
            show_message(
                "OxNetLab",
                "O backend não ficou pronto a tempo.\n"
                "Verifique se a porta não está bloqueada e consulte os logs em:\n"
                f"{user_data_dir() / 'logs'}",
                error=True,
            )
            return 1

        write_instance(port, os.getpid())
        url = f"http://127.0.0.1:{port}/monitor"
        logger.info("UI ready at %s", url)

        if args.no_window:
            logger.info("--no-window: backend running, waiting for shutdown")
            try:
                while thread.is_alive():
                    time.sleep(0.5)
            except KeyboardInterrupt:
                pass
            return 0

        try:
            logger.info("Creating WebView window")
            _open_webview(url, args.start_fullscreen)
            logger.info("WebView window closed")
        except Exception as exc:  # noqa: BLE001
            logger.exception("WebView failed")
            show_message(
                "OxNetLab",
                "Não foi possível abrir a janela nativa (WebView2).\n"
                "Instale o Microsoft Edge WebView2 Runtime e tente novamente.\n\n"
                f"Detalhe: {exc}",
                error=True,
            )
            exit_code = 1
    except Exception as exc:  # noqa: BLE001
        logger.exception("Desktop startup failed")
        show_message("OxNetLab", f"Falha ao iniciar:\n{exc}", error=True)
        exit_code = 1
    finally:
        if server is not None and thread is not None:
            _stop_uvicorn(server, thread)
        clear_instance()
        lock.release()
        logger.info("OxNetLab desktop shutdown complete")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
