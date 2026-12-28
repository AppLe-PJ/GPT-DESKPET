"""Build from a clean checkout with Python, PyInstaller and Pillow installed."""

import shutil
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

# Chrome launches a console host with stdin/stdout pipes. Keep the GUI windowless.

bundle = root / "dist" / "Astra"
shutil.copytree(root / "chrome", bundle / "Chrome", ignore=shutil.ignore_patterns("_metadata"))
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--console",
        "--onedir",
        "--noupx",
        "--distpath",
        str(bundle / "_internal"),
        "--name",
        "AstraBridge",
        "astra/browser.py",
    ],
    cwd=root,
    check=True,
)
(bundle / "_internal" / "AstraBridge").rename(bundle / "_internal" / "bridge")
