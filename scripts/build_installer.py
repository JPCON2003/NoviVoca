"""Compile the Inno Setup 6 Windows installer and generate SHA256SUMS.txt."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from novivoca import __version__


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


def write_sha256sums(installer_path: Path) -> tuple[Path, str]:
    h = hashlib.sha256()
    with installer_path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    digest = h.hexdigest().lower()
    sums_file = installer_path.parent / "SHA256SUMS.txt"
    sums_file.write_text(f"{digest}  {installer_path.name}\n", encoding="utf-8")
    return sums_file, digest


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

    installer_exe = ROOT / "output" / f"NoviVoca_Setup_v{__version__}.exe"
    if not installer_exe.exists():
        print("ERROR: Installer not produced at:", installer_exe)
        return 1

    sums_file, digest = write_sha256sums(installer_exe)
    size_mb = installer_exe.stat().st_size / (1024 * 1024)
    print(f"Installer built successfully: {installer_exe} ({size_mb:.2f} MB)")
    print(f"SHA-256 ({sums_file.name}): {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
