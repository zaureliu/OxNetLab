"""Build the OxNetLab portable Windows distribution.

Produces release/OxNetLab-Portable/ with OxNetLab.exe and bundled runtime.
Does not mix artifacts with source. Does not commit or push.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BACKEND = PROJECT / "backend"
FRONTEND = PROJECT / "frontend"
PACKAGING = PROJECT / "packaging"
RELEASE_ROOT = PROJECT / "release" / "OxNetLab-Portable"
DIST_DIR = PROJECT / "dist" / "OxNetLab"
VENV_PY = PROJECT / ".venv" / "Scripts" / "python.exe"
README_NAME = "LEIA-ME.txt"
VERSION = "1.2.2"


def run(args: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(args))
    subprocess.run(args, cwd=str(cwd or PROJECT), check=True)


def python_exe() -> Path:
    if VENV_PY.is_file():
        return VENV_PY
    return Path(sys.executable)


def build_frontend(py: Path) -> None:
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("npm is required to build the frontend bundle")
    run([npm, "run", "build"], cwd=FRONTEND)
    index = FRONTEND / "dist" / "index.html"
    if not index.is_file():
        raise SystemExit(f"frontend build did not produce {index}")


def install_packaging_deps(py: Path) -> None:
    req = PACKAGING / "requirements-package.txt"
    run([str(py), "-m", "pip", "install", "-r", str(req)])


def run_pyinstaller(py: Path) -> None:
    spec = PACKAGING / "oxnetlab.spec"
    run(
        [
            str(py),
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(PROJECT / "dist"),
            "--workpath",
            str(PROJECT / "build" / "pyinstaller"),
            str(spec),
        ]
    )
    exe = DIST_DIR / "OxNetLab.exe"
    if not exe.is_file():
        raise SystemExit(f"PyInstaller did not produce {exe}")


def copy_release() -> None:
    if RELEASE_ROOT.exists():
        shutil.rmtree(RELEASE_ROOT)
    RELEASE_ROOT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        DIST_DIR,
        RELEASE_ROOT,
        ignore=shutil.ignore_patterns("*.pyc", "__pycache__", "*.pyo"),
    )
    (RELEASE_ROOT / README_NAME).write_text(portable_readme(), encoding="utf-8")
    print(f"Release copied to {RELEASE_ROOT}")


def portable_readme() -> str:
    return f"""OxNetLab {VERSION} — aplicação portátil para Windows
=====================================================

Como iniciar
  Dê um duplo clique em OxNetLab.exe.
  Aguarde alguns segundos até o painel abrir em Monitor Mode.

Requisitos mínimos
  Windows 10/11 (64-bit)
  Microsoft Edge WebView2 Runtime (já incluído no Windows 11 e na maioria do Windows 10)
  Não é necessário Python, Node, npm, pip nem instalação.

Monitor Mode
  A distribuição portátil inicia em modo somente leitura.
  A interface mostra métricas, gráficos, status e alertas.
  Endpoints que alteram configuração, destinos, DNS, HTTP ou alertas
  são rejeitados pelo backend (HTTP 403).
  Para o modo laboratório (edições): OxNetLab.exe --lab

Fullscreen
  F11 ou o botão "Tela cheia".
  Início em tela cheia: OxNetLab.exe --start-fullscreen

Métricas
  CPU, RAM, disco, throughput local, latência, jitter, packet loss,
  conectividade (interface, gateway, Internet, DNS), health operacional
  e alertas. Internet é uma métrica observada, não uma dependência da UI.

Como encerrar
  Feche a janela. O backend filho, timers e ping.exe são encerrados juntos.

Segunda instância
  Uma segunda abertura informa que o OxNetLab já está em execução e sai.

Logs e dados
  Banco SQLite, logs rotativos (máx. ~8 MB) e posição da janela:
    %LOCALAPPDATA%\\OxNetLab\\
  Nada é gravado no diretório do executável.
  Nenhuma telemetria é enviada a terceiros.

Assinatura digital
  O executável NÃO é assinado digitalmente. O Windows SmartScreen pode
  avisar na primeira execução. Isso é esperado.

Versão
  {VERSION}
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-frontend", action="store_true")
    parser.add_argument("--skip-install", action="store_true")
    args = parser.parse_args()
    py = python_exe()
    if not args.skip_frontend:
        build_frontend(py)
    if not args.skip_install:
        install_packaging_deps(py)
    run_pyinstaller(py)
    copy_release()
    size = sum(path.stat().st_size for path in RELEASE_ROOT.rglob("*") if path.is_file())
    print(f"Package size: {size / (1024 * 1024):.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
