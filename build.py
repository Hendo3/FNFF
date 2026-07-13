#!/usr/bin/env python3
"""Build script for PyInstaller.

Usage examples:
  python build.py            # default: onedir, windowed
  python build.py --onefile  # single executable
  python build.py --console  # show console

Notes:
- This project imports `fnff` from `src/`, so we pass `--paths src`.
- PyInstaller is not listed in requirements.txt; install it with:
    python -m pip install pyinstaller
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
ENTRYPOINT = SRC_DIR / "main.py"
DEFAULT_APP_NAME = "FNFF Combat Calculator"



def _run(cmd: list[str]) -> int:
    print("+", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the app using PyInstaller")
    parser.add_argument("--name", default=DEFAULT_APP_NAME, help="App name (dist folder / executable name)")
    parser.add_argument("--onefile", action="store_true", help="Build a single-file executable")
    parser.add_argument("--onedir", action="store_true", help="Build a folder-based distribution (default)")
    parser.add_argument("--console", action="store_true", help="Enable console output")
    parser.add_argument("--clean", action="store_true", help="Clean PyInstaller cache and remove build artifacts")
    parser.add_argument("--distpath", default="dist", help="Output dist path")
    parser.add_argument("--workpath", default="build", help="Output work path")
    parser.add_argument("--specpath", default="build", help="Spec output path")
    args = parser.parse_args()

    if not ENTRYPOINT.exists():
        print(f"Erro: entrypoint não encontrado: {ENTRYPOINT}", file=sys.stderr)
        return 2

    pyinstaller = shutil.which("pyinstaller")
    if pyinstaller is None:
        # Prefer calling module so venv installs work even without script shim
        try:
            import PyInstaller  # noqa: F401
        except Exception:
            print("PyInstaller não está instalado.")
            print("Instale com: python -m pip install pyinstaller")
            return 2

    if args.clean:
        # Remove common artifact folders
        for p in [ROOT / args.workpath, ROOT / args.distpath]:
            if p.exists():
                shutil.rmtree(p)
        # Remove spec file(s)
        spec = ROOT / args.specpath / f"{args.name}.spec"
        if spec.exists():
            spec.unlink()

    # Default to onedir unless onefile specified
    mode_flags: list[str]
    if args.onefile:
        mode_flags = ["--onedir"]
    else:
        # If user explicitly asked onedir, keep it; otherwise default for onefile
        mode_flags = ["--onefile"]

    window_flags: list[str]
    if args.console:
        window_flags = ["--console"]
    else:
        # For GUI apps (Qt), no console by default
        window_flags = ["--windowed"]

    # Ensure paths are normalized for PyInstaller
    distpath = str((ROOT / args.distpath).resolve())
    workpath = str((ROOT / args.workpath).resolve())
    specpath = str((ROOT / args.specpath).resolve())

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        args.name,
        "--distpath",
        distpath,
        "--workpath",
        workpath,
        "--specpath",
        specpath,
        "--paths",
        str(SRC_DIR),
        *mode_flags,
        *window_flags,
        str(ENTRYPOINT),
    ]

    # Help PyInstaller find Qt plugins in some environments
    os.environ.setdefault("QT_QPA_PLATFORM", os.environ.get("QT_QPA_PLATFORM", ""))

    return _run(cmd)


if __name__ == "__main__":
    raise SystemExit(main())


