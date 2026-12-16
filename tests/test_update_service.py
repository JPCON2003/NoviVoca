"""Tests for GitHub Releases update checker, SHA-256 verification, and pre-update backups."""

from __future__ import annotations

import hashlib
import io
import json
import urllib.error
from pathlib import Path
from unittest.mock import patch

import pytest

from novivoca.core.container import AppContainer
from novivoca.core.update_service import (
    UpdateService,
    compute_sha256,
    is_newer_version,
    parse_sha256_sums,
    parse_version,
)
from novivoca.models.domain import UpdateInfo


class _FakeResponse(io.BytesIO):
    def __init__(self, payload: bytes, headers: dict[str, str] | None = None) -> None:
        super().__init__(payload)
        self.headers = headers or {"Content-Length": str(len(payload))}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def test_version_parsing_and_comparison() -> None:
    assert parse_version("v1.1.0") == (1, 1, 0)
    assert parse_version("1.10.2") == (1, 10, 2)
    assert is_newer_version("v1.1.0", "1.0.0") is True
    assert is_newer_version("1.10.0", "1.2.0") is True
    assert is_newer_version("v1.1.0", "1.1.0") is False
    assert is_newer_version("v1.0.9", "1.1.0") is False


def test_parse_sha256sums() -> None:
    digest = "a" * 64
    text = f"# checksums\n{digest}  NoviVoca_Setup_v1.1.0.exe\n{'b' * 64}  other.zip\n"
    assert parse_sha256_sums(text, "NoviVoca_Setup_v1.1.0.exe") == digest
    assert parse_sha256_sums(text, "missing.exe") is None


def test_check_for_updates_available_up_to_date_and_offline(app_container: AppContainer) -> None:
    svc = UpdateService(app_container.backup_service, current_version="1.0.0")
    fake_release = json.dumps(
        {
            "tag_name": "v1.1.0",
            "name": "NoviVoca v1.1.0",
            "body": "- Added Tests tab\n- Added updater",
            "html_url": "https://github.com/JPCON2003/NoviVoca/releases/tag/v1.1.0",
            "assets": [
                {
                    "name": "NoviVoca_Setup_v1.1.0.exe",
                    "browser_download_url": "https://example.invalid/NoviVoca_Setup_v1.1.0.exe",
                    "size": 1024,
                },
                {
                    "name": "SHA256SUMS.txt",
                    "browser_download_url": "https://example.invalid/SHA256SUMS.txt",
                    "size": 100,
                },
            ],
        }
    ).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=_FakeResponse(fake_release)):
        res = svc.check_for_updates()
    assert res.status == "update_available"
    assert res.info is not None
    assert res.info.latest_version == "1.1.0"
    assert res.info.installer_name == "NoviVoca_Setup_v1.1.0.exe"
    assert res.info.checksums_url.endswith("SHA256SUMS.txt")

    svc_current = UpdateService(app_container.backup_service, current_version="1.1.0")
    with patch("urllib.request.urlopen", return_value=_FakeResponse(fake_release)):
        res_same = svc_current.check_for_updates()
    assert res_same.status == "up_to_date"

    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
        res_off = svc.check_for_updates()
    assert res_off.status == "offline"


def test_download_installer_verifies_sha256_and_rejects_corrupt(
    app_container: AppContainer,
    tmp_path: Path,
) -> None:
    svc = UpdateService(app_container.backup_service, current_version="1.0.0")
    binary_data = b"MZ_FAKE_NOVIVOCA_INSTALLER_PAYLOAD" * 256
    good_hash = hashlib.sha256(binary_data).hexdigest()
    good_sums = f"{good_hash}  NoviVoca_Setup_v1.1.0.exe\n".encode("utf-8")
    bad_sums = f"{'0' * 64}  NoviVoca_Setup_v1.1.0.exe\n".encode("utf-8")

    info = UpdateInfo(
        current_version="1.0.0",
        latest_version="1.1.0",
        tag_name="v1.1.0",
        release_name="v1.1.0",
        release_notes="",
        release_url="https://example.invalid/rel",
        installer_name="NoviVoca_Setup_v1.1.0.exe",
        installer_url="https://example.invalid/setup.exe",
        installer_size=len(binary_data),
        checksums_url="https://example.invalid/SHA256SUMS.txt",
    )

    # 1. Valid SHA-256 passes
    def _mock_open_good(req, timeout=60.0):
        if req.full_url.endswith("SHA256SUMS.txt"):
            return _FakeResponse(good_sums)
        return _FakeResponse(binary_data)

    progress_events: list[tuple[int, int]] = []
    with patch("urllib.request.urlopen", side_effect=_mock_open_good):
        saved = svc.download_installer(
            info,
            progress_cb=lambda d, tot: progress_events.append((d, tot)),
            dest_dir=tmp_path / "dl_ok",
        )
    assert saved.exists()
    assert compute_sha256(saved) == good_hash
    assert len(progress_events) >= 1

    # 2. Tampered SHA-256 MUST fail and leave no corrupt installer behind!
    def _mock_open_bad(req, timeout=60.0):
        if req.full_url.endswith("SHA256SUMS.txt"):
            return _FakeResponse(bad_sums)
        return _FakeResponse(binary_data)

    with patch("urllib.request.urlopen", side_effect=_mock_open_bad):
        with pytest.raises(ValueError, match="SHA-256"):
            svc.download_installer(info, dest_dir=tmp_path / "dl_bad")
    assert not (tmp_path / "dl_bad" / "NoviVoca_Setup_v1.1.0.exe").exists()


def test_pre_update_backup_creates_valid_snapshot(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    snap = app_container.update_service.create_pre_update_backup("1.1.0")
    assert snap.exists()
    val = app_container.backup_service.validate_backup(snap)
    assert val.is_valid is True and val.lesson_count == 1
