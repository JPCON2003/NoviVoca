"""Build the standalone Windows 64-bit NoviVoca executable via PyInstaller."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    dist_dir = ROOT / "dist" / "NoviVoca"
    build_dir = ROOT / "build"
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    if build_dir.exists():
        shutil.rmtree(build_dir)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        str(ROOT / "NoviVoca.spec"),
    ]
    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        return res.returncode

    exe_path = dist_dir / "NoviVoca.exe"
    if not exe_path.exists():
        print("ERROR: Expected executable not found at:", exe_path)
        return 1

    print("Build succeeded:", exe_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
