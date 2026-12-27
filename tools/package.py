"""Build from a clean checkout with Python, PyInstaller and Pillow installed."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--onedir",
        "--noupx",
        "--name",
        "Astra",
        "--icon",
        "assets/astra/idle.png",
        "--add-data",
        "assets:assets",
        "--add-data",
        "astra/gemini.mjs:astra",
        "--add-data",
        "licenses:licenses",
        "launch.py",
    ],
    cwd=root,
    check=True,
)
