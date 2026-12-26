"""Build the Python sidecar binary with PyInstaller (--onedir).

Output: desktop/src-tauri/sidecar/aifb-sidecar/ (folder; Tauri bundles it
as a resource). The Camoucat engine is NOT bundled: it downloads on first
run (~1.3 GB) into the app data dir.
"""
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
out = root / "desktop" / "src-tauri" / "sidecar"
subprocess.run([
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir",
    "--name", "aifb-sidecar",
    "--distpath", str(out), "--workpath", str(root / ".tmp" / "pyi"),
    "--specpath", str(root / ".tmp" / "pyi"),
    "--add-data", f"{root/'src'/'aifb'/'api'/'static'}{os.pathsep}aifb/api/static",
    "--collect-submodules", "aifb",
    "--collect-all", "camoucat",
    "--collect-all", "playwright",
    "--collect-all", "camoucore",
    # camoucore's data-bearing dependencies (trajectories, fingerprint
    # generators, UA/language tables) must ship as files, not just code.
    "--collect-all", "cursory",
    "--collect-all", "fpgen",
    "--collect-all", "ua_parser",
    "--collect-all", "language_tags",
    "--collect-all", "screeninfo",
    "--collect-all", "myuri",
    "--collect-all", "maxminddb",
    "--collect-all", "inquirer",
    "--collect-all", "rich",
    "--collect-all", "rich_click",
    "--collect-all", "keyring",
    str(root / "desktop" / "sidecar_entry.py"),
], check=True)
print("sidecar built:", out / "aifb-sidecar")
