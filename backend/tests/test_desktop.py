"""Desktop lifecycle helpers (no WebView, no live server)."""
import os
import socket
import tempfile
from pathlib import Path

from app.desktop import (
    PREFERRED_PORT,
    bootstrap_env,
    find_free_port,
    parse_args,
    wait_for_health,
)
from app.paths import default_db_path, is_frozen, user_data_dir


def test_parse_args_defaults():
    args = parse_args([])
    assert args.lab is False
    assert args.port == 0
    assert args.no_window is False
    assert args.start_fullscreen is False


def test_parse_args_lab_and_port():
    args = parse_args(["--lab", "--port", "18001", "--no-window"])
    assert args.lab is True
    assert args.port == 18001
    assert args.no_window is True


def test_find_free_port_bindable():
    port = find_free_port(PREFERRED_PORT)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", port))


def test_find_free_port_skips_occupied():
    occupied = find_free_port(PREFERRED_PORT)
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.bind(("127.0.0.1", occupied))
    holder.listen(1)
    try:
        next_port = find_free_port(occupied)
        assert next_port != occupied
    finally:
        holder.close()


def test_bootstrap_env_sets_loopback_and_user_data(monkeypatch):
    keys = [
        "OXNET_HOST",
        "OXNET_MONITOR_MODE",
        "OXNET_DB_PATH",
        "OXNET_SERVE_FRONTEND",
        "OXNET_LOG_FILE",
        "OXNET_USER_DATA",
    ]
    snapshot = {key: os.environ.get(key) for key in keys}
    tmp = Path(tempfile.mkdtemp(prefix="oxnetlab_desktop_"))
    try:
        for key in keys:
            os.environ.pop(key, None)
        os.environ["OXNET_USER_DATA"] = str(tmp)
        args = parse_args([])
        bootstrap_env(args)
        assert os.environ["OXNET_HOST"] == "127.0.0.1"
        assert os.environ["OXNET_MONITOR_MODE"] == "1"
        assert os.environ["OXNET_SERVE_FRONTEND"] == "1"
        assert os.environ["OXNET_DB_PATH"].endswith("oxnetlab.db")
        lab = parse_args(["--lab"])
        bootstrap_env(lab)
        assert os.environ["OXNET_MONITOR_MODE"] == "0"
    finally:
        for key, value in snapshot.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_wait_for_health_timeout_on_dead_port():
    port = find_free_port(19000)
    assert wait_for_health(port, timeout=0.4) is None


def test_paths_not_frozen_in_tests():
    assert is_frozen() is False
    assert "OxNetLab" in str(user_data_dir()) or os.getenv("OXNET_USER_DATA")
    path = default_db_path()
    assert path.name.endswith(".db")
