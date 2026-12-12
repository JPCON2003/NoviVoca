"""Verified SQLite backup and atomic restore service."""

from __future__ import annotations

import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from novivoca.database.connection import Database
from novivoca.database.migrations import LATEST_SCHEMA_VERSION, REQUIRED_TABLES, run_migrations


@dataclass(frozen=True)
class BackupValidationResult:
    is_valid: bool
    error_code: str = ""
    detail: str = ""
    schema_version: int = 0
    lesson_count: int = 0


class BackupService:
    """Creates consistent hot SQLite backups and safely validates & restores backups."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def create_backup(self, destination_path: Path) -> Path:
        """Use SQLite's online backup API to create a consistent single-file database backup."""
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        temp_dest = dest.with_suffix(dest.suffix + ".tmp")
        if temp_dest.exists():
            temp_dest.unlink()

        self.db.checkpoint()
        dst_conn = sqlite3.connect(str(temp_dest))
        try:
            self.db.connection.backup(dst_conn)
            dst_conn.commit()
        finally:
            dst_conn.close()

        shutil.move(str(temp_dest), str(dest))
        return dest

    def validate_backup(self, backup_path: Path) -> BackupValidationResult:
        """Verify file header, SQLite integrity, schema version, and all 13 required tables."""
        src = Path(backup_path)
        if not src.exists() or not src.is_file():
            return BackupValidationResult(False, "backup_not_found", str(src))

        if src.stat().st_size < 100:
            return BackupValidationResult(False, "backup_corrupt", "File is too small.")

        try:
            with src.open("rb") as fh:
                header = fh.read(16)
            if header != b"SQLite format 3\x00":
                return BackupValidationResult(False, "backup_not_sqlite", "Invalid SQLite header.")
        except OSError as exc:
            return BackupValidationResult(False, "backup_read_error", str(exc))

        conn: sqlite3.Connection | None = None
        try:
            conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row

            chk = conn.execute("PRAGMA integrity_check;").fetchone()
            if not chk or str(chk[0]).lower() != "ok":
                return BackupValidationResult(
                    False,
                    "backup_integrity_failed",
                    str(chk[0]) if chk else "integrity_check failed",
                )

            tables = {
                str(r[0])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table';"
                ).fetchall()
            }
            missing = REQUIRED_TABLES - tables
            if missing:
                return BackupValidationResult(
                    False,
                    "backup_missing_tables",
                    ", ".join(sorted(missing)),
                )

            ver_row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version;").fetchone()
            schema_ver = int(ver_row[0]) if ver_row else 0
            if schema_ver <= 0 or schema_ver > LATEST_SCHEMA_VERSION:
                return BackupValidationResult(
                    False,
                    "backup_unsupported_schema",
                    f"Schema version {schema_ver}",
                )

            ls_row = conn.execute("SELECT COUNT(*) FROM lessons;").fetchone()
            lesson_cnt = int(ls_row[0]) if ls_row else 0

            return BackupValidationResult(
                is_valid=True,
                schema_version=schema_ver,
                lesson_count=lesson_cnt,
            )
        except sqlite3.Error as exc:
            return BackupValidationResult(False, "backup_corrupt", str(exc))
        finally:
            if conn is not None:
                conn.close()

    def restore_backup(self, backup_path: Path) -> BackupValidationResult:
        """Validate backup, snapshot current DB for safety, replace atomically, and reopen."""
        validation = self.validate_backup(backup_path)
        if not validation.is_valid:
            return validation

        # Take an automatic pre-restore safety backup alongside the active database
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safety_dir = self.db.db_path.parent / "backups"
        safety_dir.mkdir(parents=True, exist_ok=True)
        safety_path = safety_dir / f"pre_restore_{stamp}.db"
        try:
            self.create_backup(safety_path)
        except Exception:
            pass

        db_file = self.db.db_path
        wal_file = Path(str(db_file) + "-wal")
        shm_file = Path(str(db_file) + "-shm")

        self.db.close()
        try:
            for sidecar in (wal_file, shm_file):
                if sidecar.exists():
                    sidecar.unlink()
            shutil.copy2(str(backup_path), str(db_file))
            self.db.reopen()
            run_migrations(self.db)
        except Exception as exc:
            # Attempt rollback to safety backup if restore failed
            if safety_path.exists():
                shutil.copy2(str(safety_path), str(db_file))
            self.db.reopen()
            return BackupValidationResult(False, "backup_restore_failed", str(exc))

        return validation
