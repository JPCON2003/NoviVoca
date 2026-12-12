"""Smoke-test the PyInstaller standalone executable without Python on PATH."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    exe_path = ROOT / "dist" / "NoviVoca" / "NoviVoca.exe"
    if not exe_path.exists():
        print("ERROR: Executable not found:", exe_path)
        return 1

    with tempfile.TemporaryDirectory() as td:
        data_dir = Path(td) / "isolated_data"
        env = dict(os.environ)
        env["NOVIVOCA_DATA_DIR"] = str(data_dir)
        env["QT_QPA_PLATFORM"] = "offscreen"
        env.pop("PYTHONPATH", None)
        # Remove Python directories from PATH to simulate a clean Windows PC without Python
        env["PATH"] = r"C:\Windows\System32;C:\Windows"

        proc = subprocess.Popen([str(exe_path)], env=env)
        db_file = data_dir / "novivoca.db"
        for _ in range(60):
            if db_file.exists() and db_file.stat().st_size > 0:
                time.sleep(1.0)
                break
            if proc.poll() is not None:
                break
            time.sleep(0.25)

        alive = proc.poll() is None
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

        if not alive:
            print(f"ERROR: NoviVoca.exe exited prematurely with code {proc.returncode}")
            return 1
        if not db_file.exists():
            print("ERROR: novivoca.db was not created by standalone executable.")
            return 1

        conn = sqlite3.connect(str(db_file))
        try:
            tables = {
                str(r[0])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table';"
                ).fetchall()
            }
            lang_cnt = int(conn.execute("SELECT COUNT(*) FROM languages;").fetchone()[0])
        finally:
            conn.close()

        if len(tables) < 13 or lang_cnt != 40:
            print(f"ERROR: Unexpected DB state: tables={len(tables)}, languages={lang_cnt}")
            return 1

        print(f"Standalone frozen NoviVoca.exe verified OK (tables={len(tables)}, languages={lang_cnt})")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
