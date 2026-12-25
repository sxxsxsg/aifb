"""Build the Python sidecar binary with PyInstaller (--onedir).

Output: desktop/src-tauri/sidecar/aifb-sidecar/ (folder; Tauri bundles it
as a resource). The Camoucat engine is NOT bundled: it downloads on first
run (~1.3 GB) into the app data dir.
"""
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
    "--add-data", f"{root/'src'/'aifb'/'api'/'static'}:aifb/api/static",
    "--collect-submodules", "aifb",
    str(root / "desktop" / "sidecar_entry.py"),
], check=True)
print("sidecar built:", out / "aifb-sidecar")
