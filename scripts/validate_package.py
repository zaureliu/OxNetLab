"""Validate the portable distribution without using the development tree at runtime."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RELEASE = PROJECT / "release" / "OxNetLab-Portable"
EXE = RELEASE / "OxNetLab.exe"


def find_listening_pid(port: int) -> int | None:
    try:
        output = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True,
            encoding="oem",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    needle = f"127.0.0.1:{port}"
    for line in output.splitlines():
        if needle in line and "LISTENING" in line:
            parts = line.split()
            if parts:
                try:
                    return int(parts[-1])
                except ValueError:
                    continue
    return None


def health(port: int) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2.0) as response:
            if response.status == 200:
                return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    return None


def runtime(port: int) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/runtime", timeout=2.0) as response:
            if response.status == 200:
                return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    return None


def post_blocked(port: int) -> bool:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/targets",
        data=json.dumps({"name": "x", "address": "10.1.2.3"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(req, timeout=2.0)
        return False
    except urllib.error.HTTPError as exc:
        return exc.code == 403


def main() -> int:
    if not EXE.is_file():
        print(f"FAIL: missing {EXE}")
        return 1

    # Refuse accidental use of the repo venv / node_modules.
    env = os.environ.copy()
    data = Path(tempfile.mkdtemp(prefix="oxnetlab_pkg_"))
    env["OXNET_USER_DATA"] = str(data)
    env["OXNET_DB_PATH"] = str(data / "oxnetlab.db")
    env["OXNET_LOG_FILE"] = str(data / "oxnetlab.log")
    env["OXNET_PORT"] = "17321"
    env.pop("VIRTUAL_ENV", None)

    proc = subprocess.Popen(
        [str(EXE), "--no-window", "--port", "17321"],
        cwd=str(RELEASE),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        body = None
        for _ in range(50):
            if proc.poll() is not None:
                print(f"FAIL: executable exited early with {proc.returncode}")
                return 1
            body = health(17321)
            if body and body.get("database_ok"):
                break
            time.sleep(0.4)
        if not body:
            print("FAIL: health never became ready")
            return 1
        info = runtime(17321)
        if not info or not info.get("monitor_mode"):
            print(f"FAIL: runtime monitor_mode expected true, got {info}")
            return 1
        if not post_blocked(17321):
            print("FAIL: mutation was not blocked in Monitor Mode")
            return 1
        ui = urllib.request.urlopen("http://127.0.0.1:17321/monitor", timeout=3.0)
        html = ui.read().decode("utf-8", errors="replace")
        if "<div id=\"root\">" not in html and "root" not in html:
            print("FAIL: frontend index.html not served")
            return 1
        print("PASS: executable health + monitor mode + frontend")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        time.sleep(0.6)
        leftover = find_listening_pid(17321)
        if leftover:
            print(f"FAIL: port 17321 still listening pid={leftover}")
            return 1
        print("PASS: clean shutdown, port released")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
