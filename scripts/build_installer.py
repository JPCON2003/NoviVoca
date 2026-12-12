"""Compile the Inno Setup 6 Windows installer (output/NoviVoca_Setup_v1.0.0.exe)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def find_iscc() -> Path | None:
    on_path = shutil.which("iscc")
    if on_path:
        return Path(on_path)
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def main() -> int:
    exe_path = ROOT / "dist" / "NoviVoca" / "NoviVoca.exe"
    if not exe_path.exists():
        print("ERROR: Build dist/NoviVoca/NoviVoca.exe first via scripts/build_exe.py")
        return 1

    iscc = find_iscc()
    if iscc is None:
        print("ERROR: Inno Setup 6 (ISCC.exe) not found.")
        return 1

    iss_file = ROOT / "installer" / "NoviVoca.iss"
    cmd = [str(iscc), str(iss_file)]
    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        return res.returncode

    installer_exe = ROOT / "output" / "NoviVoca_Setup_v1.0.0.exe"
    if not installer_exe.exists():
        print("ERROR: Installer not produced at:", installer_exe)
        return 1

    size_mb = installer_exe.stat().st_size / (1024 * 1024)
    print(f"Installer built successfully: {installer_exe} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
