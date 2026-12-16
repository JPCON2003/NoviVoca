"""Privacy-respecting GitHub Releases update checker, SHA-256 verifier, and direct updater."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from novivoca import RELEASES_API_URL, RELEASES_PAGE_URL, __version__
from novivoca.config.paths import get_app_root
from novivoca.core.backup_service import BackupService
from novivoca.models.domain import UpdateCheckResult, UpdateInfo

_VERSION_RE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")


def parse_version(version_str: str) -> tuple[int, int, int]:
    """Parse semantic version string like 'v1.1.0' or '1.0.0' into a comparable 3-tuple."""
    m = _VERSION_RE.search(version_str.strip())
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def is_newer_version(candidate: str, current: str = __version__) -> bool:
    return parse_version(candidate) > parse_version(current)


def parse_sha256_sums(content: str, target_filename: str) -> Optional[str]:
    """Extract lowercase SHA-256 hex digest for `target_filename` from SHA256SUMS.txt."""
    target_lower = target_filename.strip().lower()
    for line in content.splitlines():
        clean = line.strip()
        if not clean or clean.startswith("#"):
            continue
        parts = clean.split()
        if len(parts) >= 2:
            digest = parts[0].strip().lower()
            fname = parts[-1].lstrip("*").strip()
            if len(digest) == 64 and all(c in "0123456789abcdef" for c in digest):
                if Path(fname).name.lower() == target_lower:
                    return digest
    return None


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def is_frozen_install() -> bool:
    return bool(getattr(sys, "frozen", False))


def is_git_source_checkout() -> bool:
    if is_frozen_install():
        return False
    return (get_app_root() / ".git").exists()


class UpdateService:
    """Checks public GitHub Releases without transmitting user data and applies verified updates."""

    def __init__(
        self,
        backup_service: BackupService,
        api_url: str = RELEASES_API_URL,
        current_version: str = __version__,
    ) -> None:
        self.backup_service = backup_service
        self.api_url = api_url
        self.current_version = current_version

    def check_for_updates(self, timeout: float = 6.0) -> UpdateCheckResult:
        """Query GitHub's public latest release endpoint. Never sends any user or device data."""
        req = urllib.request.Request(
            self.api_url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"NoviVoca/{self.current_version}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
        except urllib.error.URLError as exc:
            return UpdateCheckResult(status="offline", error_detail=str(exc.reason))
        except TimeoutError:
            return UpdateCheckResult(status="offline", error_detail="timeout")
        except Exception as exc:
            return UpdateCheckResult(status="error", error_detail=str(exc))

        tag_name = str(data.get("tag_name") or "").strip()
        if not tag_name:
            return UpdateCheckResult(status="error", error_detail="Missing tag_name in release metadata.")

        latest_clean = tag_name.lstrip("vV")
        installer_name = ""
        installer_url = ""
        installer_size = 0
        checksums_url = ""

        for asset in data.get("assets") or []:
            name = str(asset.get("name") or "")
            url = str(asset.get("browser_download_url") or "")
            lower = name.lower()
            if lower.endswith(".exe") and "setup" in lower:
                installer_name = name
                installer_url = url
                installer_size = int(asset.get("size") or 0)
            elif lower == "sha256sums.txt":
                checksums_url = url

        info = UpdateInfo(
            current_version=self.current_version,
            latest_version=latest_clean,
            tag_name=tag_name,
            release_name=str(data.get("name") or tag_name),
            release_notes=str(data.get("body") or "").strip(),
            release_url=str(data.get("html_url") or RELEASES_PAGE_URL),
            installer_name=installer_name,
            installer_url=installer_url,
            installer_size=installer_size,
            checksums_url=checksums_url,
            published_at=str(data.get("published_at") or ""),
        )

        if is_newer_version(latest_clean, self.current_version):
            return UpdateCheckResult(status="update_available", info=info)
        return UpdateCheckResult(status="up_to_date", info=info)

    def create_pre_update_backup(self, target_version: str) -> Path:
        """Create a consistent SQLite backup before running any update operation."""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_ver = re.sub(r"[^0-9A-Za-z._-]+", "_", target_version.strip()) or "update"
        backup_dir = self.backup_service.db.db_path.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        dest = backup_dir / f"pre_update_v{safe_ver}_{stamp}.db"
        return self.backup_service.create_backup(dest)

    def fetch_expected_sha256(self, checksums_url: str, installer_name: str, timeout: float = 10.0) -> Optional[str]:
        if not checksums_url or not installer_name:
            return None
        req = urllib.request.Request(
            checksums_url,
            headers={"User-Agent": f"NoviVoca/{self.current_version}"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read().decode("utf-8", errors="replace")
        return parse_sha256_sums(content, installer_name)

    def download_installer(
        self,
        info: UpdateInfo,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        dest_dir: Optional[Path] = None,
    ) -> Path:
        """Download the Windows installer from GitHub Releases and verify SHA-256 if available."""
        if not info.installer_url or not info.installer_name:
            raise ValueError("Release does not include a downloadable Windows installer asset.")

        target_dir = Path(dest_dir) if dest_dir is not None else Path(tempfile.gettempdir()) / "NoviVoca_Updates"
        target_dir.mkdir(parents=True, exist_ok=True)
        dest_file = target_dir / info.installer_name
        part_file = dest_file.with_suffix(dest_file.suffix + ".part")
        if part_file.exists():
            part_file.unlink()

        req = urllib.request.Request(
            info.installer_url,
            headers={"User-Agent": f"NoviVoca/{self.current_version}"},
        )
        downloaded = 0
        try:
            with urllib.request.urlopen(req, timeout=60.0) as resp:
                total = int(resp.headers.get("Content-Length") or info.installer_size or 0)
                with part_file.open("wb") as fh:
                    while True:
                        if cancel_check and cancel_check():
                            raise InterruptedError("Download cancelled by user.")
                        chunk = resp.read(128 * 1024)
                        if not chunk:
                            break
                        fh.write(chunk)
                        downloaded += len(chunk)
                        if progress_cb:
                            progress_cb(downloaded, total)
        except Exception:
            if part_file.exists():
                try:
                    part_file.unlink()
                except OSError:
                    pass
            raise

        # Cryptographically verify SHA-256 whenever SHA256SUMS.txt is provided on the release
        if info.checksums_url:
            expected = self.fetch_expected_sha256(info.checksums_url, info.installer_name)
            if expected:
                actual = compute_sha256(part_file)
                if actual != expected:
                    part_file.unlink(missing_ok=True)
                    raise ValueError(
                        f"SHA-256 verification failed (expected {expected[:12]}..., got {actual[:12]}...)."
                    )

        if dest_file.exists():
            dest_file.unlink()
        part_file.replace(dest_file)
        return dest_file

    @staticmethod
    def launch_installer(installer_path: Path) -> None:
        """Start the downloaded Inno Setup installer cleanly on Windows."""
        if sys.platform == "win32":
            os.startfile(str(installer_path))  # type: ignore[attr-defined]
        else:
            subprocess.Popen([str(installer_path)])

    @staticmethod
    def pull_git_update() -> tuple[bool, str]:
        """Update a local git source checkout via fast-forward pull."""
        root = get_app_root()
        if not (root / ".git").exists():
            return False, "Not a git checkout."
        res = subprocess.run(
            ["git", "pull", "--ff-only", "origin", "main"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0, output

    @staticmethod
    def relaunch_source_app() -> None:
        """Spawn a fresh windowless instance of the source checkout."""
        root = get_app_root()
        launcher = root / "scripts" / "launch_novivoca.pyw"
        pythonw = root / ".venv" / "Scripts" / "pythonw.exe"
        exe = str(pythonw) if pythonw.exists() else sys.executable
        if launcher.exists():
            subprocess.Popen([exe, str(launcher)], cwd=str(root))
        else:
            subprocess.Popen([sys.executable, "-m", "novivoca"], cwd=str(root))
