<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/branding/logo_dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="assets/branding/logo_light.png" />
    <img alt="NoviVoca — Learn. Practice. Master." src="assets/branding/logo_light.png" width="480" />
  </picture>
</p>

<h1 align="center">NoviVoca</h1>

<p align="center">
  <strong>Learn. Practice. Master.</strong><br />
  Offline Windows 11 desktop application for disciplined vocabulary mastery in any language pair, built around the <strong>5+5 Mastery System</strong>.
</p>

<p align="center">
  <a href="docs/USER_GUIDE_PL.md">🇵🇱 Polska instrukcja użytkowania</a> •
  <a href="docs/USER_GUIDE_EN.md">🇬🇧 English User Guide</a> •
  <a href="docs/INSTALLATION.md">Installation Guide</a> •
  <a href="docs/ARCHITECTURE.md">Technical Architecture</a> •
  <a href="CHANGELOG.md">Changelog</a>
</p>

---

## Overview

**NoviVoca** is a standalone, 100% offline Windows 11 desktop application designed for learners who want real, verifiable vocabulary retention through active recall rather than passive recognition.

You create your own vocabulary lessons manually or by importing structured CSV files, type exact translations from memory, pass the rigorous **5+5 Mastery System**, and monitor your real study activity in a minimalist analytics dashboard.

No accounts. No login. No subscriptions. No ads. No cloud servers. No AI guessing.

---

## The 5+5 Mastery System

Every official lesson (20–100 words) progresses through two mandatory stages:

```text
STAGE 1: LEARNING (5/5 per word)  ──►  STAGE 2: EXAM (5 × 10/10 in a row)  ──►  LESSON PASSED
```

### Stage 1 — Learning Mode
- All vocabulary items are ordered **alphabetically by the source language** using locale-aware Unicode collation (independent of CSV order).
- One source word is displayed at a time; you type the translation manually without multiple-choice hints.
- **Correct answer:** increments that word's individual consecutive streak (`0/5 → 5/5`) and advances to the next unmastered word.
- **Incorrect answer:** shows your mistake in red alongside the exact translation, resets **only that word's** consecutive counter to `0/5` (all other words keep their counters), and returns you to the start of the current unmastered list.
- **Mastery (`5/5`):** once a word reaches 5 consecutive correct answers, it is marked **Mastered** and immediately removed from Stage 1 repetitions (while remaining in the lesson for exams).
- Stage 1 finishes only when **every** word in the lesson reaches `5/5`.

### Stage 2 — Exam Mode
- Unlocked strictly after Stage 1 is 100% completed.
- Generates **10 distinct random words** from the entire lesson (including mastered words), independent of CSV order.
- **Zero consecutive overlap:** no word from the immediately preceding exam can appear in the next exam (persisted in SQLite so restarting the app cannot bypass this rule). This is why official exam lessons require a minimum of **20 words** (lessons with 1–19 words can be saved as drafts).
- All 10 words are presented at once and evaluated only upon clicking **Finish and check test**.
- **5-in-a-row exam streak:** each `10/10` exam increments your streak (`1/5 → 5/5`). Any score below `10/10` resets the exam streak to `0/5` without resetting Stage 1 learning.
- Reaching **5 consecutive `10/10` exams** marks the lesson **Passed**.

---

## Screenshots

All screenshots below are direct captures of the running **NoviVoca v1.1.0** desktop application.

### Home Dashboard — Dark Mode (`#080B10`) & Light Mode (Polish UI)
<p align="center">
  <img src="docs/screenshots/home_dark.png" alt="NoviVoca Home Dashboard — Dark Mode" width="49%" />
  <img src="docs/screenshots/home_light_pl.png" alt="NoviVoca Home Dashboard — Light Mode (Polish)" width="49%" />
</p>

### Tests Hub (`Testy`) & My Lessons (with `?` Help & Generate Test)
<p align="center">
  <img src="docs/screenshots/tests_dark_pl.png" alt="NoviVoca Tests Tab" width="49%" />
  <img src="docs/screenshots/lessons_dark.png" alt="NoviVoca My Lessons View" width="49%" />
</p>

### Stage 1 (Learning Mode) & Stage 2 (Exam Mode)
<p align="center">
  <img src="docs/screenshots/learning_dark.png" alt="NoviVoca Stage 1 Learning Mode" width="49%" />
  <img src="docs/screenshots/exam_dark.png" alt="NoviVoca Stage 2 Exam Mode" width="49%" />
</p>

### Analytics Dashboard (Statistics) & CSV Import Wizard
<p align="center">
  <img src="docs/screenshots/statistics_dark.png" alt="NoviVoca Statistics Dashboard" width="49%" />
  <img src="docs/screenshots/wizard_csv_light.png" alt="NoviVoca CSV Import Wizard" width="49%" />
</p>

### Settings (Language, Themes, Backups & In-App Updates)
<p align="center">
  <img src="docs/screenshots/settings_dark_pl.png" alt="NoviVoca Settings View" width="60%" />
</p>

---

## Key Features

- **Tests Hub (`Testy` / `Tests`):** Dedicated tab for quick 10-word tests across **All words**, **Hardest words**, and every lesson you created (newest first), plus side-by-side **Repeat lesson** and **Generate test** actions for passed lessons.
- **Any Language Pair:** 40 predefined languages automatically localized in Polish and English, plus an **Other language** custom entry, full Unicode support, and right-to-left (RTL) text direction for Arabic and Hebrew.
- **Instant Live Bilingual UI:** Switch between **Polish** (default) and **English** instantly without restarting.
- **Official Visual Identity & Themes:** Light (`#FFFFFF`), Dark (`#080B10`, measured directly from the official dark NoviVoca logotype), and Windows System Default with native Windows 11 DWM titlebar integration.
- **Manual Entry, Clipboard Paste & Strict CSV Import/Export:** Keyboard-driven table (`Tab`/`Enter`/`Ctrl+V`/`Delete`), drag-and-drop CSV import with exact row-level error reporting, duplicate highlighting without silent deletion, 100-word cap without silent truncation, and spreadsheet formula-safe CSV export.
- **Local Answer Checking + Custom Alternatives:** Completely case- and punctuation-insensitive local matching (`SHARES!`, `sHaReS.`, `don't`/`dont`) that preserves diacritics and strictly rejects typos, with optional per-word alternative accepted translations stored separately in SQLite.
- **In-App Update Notifications & Verified Updates:** Optional background check against GitHub Releases (toggleable in Settings, silent offline), automatic pre-update SQLite backup, and SHA-256 verified installer download directly from the app.
- **Crash-Safe Automatic Saving:** Every learning answer, exam draft answer, exam streak, and active study second is stored atomically in SQLite (`WAL` mode). Restarting mid-lesson or mid-exam resumes at the exact same spot.
- **Full Analytics Dashboard:** 15 real KPI metrics, 4 interactive vector charts, hardest words ranking (never merging identical spellings across different lessons/languages), historical exam inspector, and filters by date range, lesson, language, and stage.
- **Verified Backup & Restore:** One-click SQLite online backup and integrity-checked restore with automatic pre-restore safety snapshot.

---

## System Requirements

- **Operating System:** Windows 11 (64-bit)
- **Runtime:** Standalone installer includes Python and all required Qt libraries — **no Python installation required**.
- **Network:** None (100% offline).

---

## Installation

1. Download **`NoviVoca_Setup_v1.1.0.exe`** from the [GitHub Releases](https://github.com/JPCON2003/NoviVoca/releases) page.
2. Run the installer and choose your installation folder (per-user installation does not require administrator privileges).
3. Launch **NoviVoca** from the Start Menu or Desktop shortcut.

> **Note on Windows SmartScreen:** `NoviVoca_Setup_v1.1.0.exe` is currently an unsigned build. Windows Defender SmartScreen may show an unrecognized publisher warning on first launch. You can verify the SHA-256 checksum via `SHA256SUMS.txt` or build the installer yourself from this repository using the instructions below.

For full installation, upgrade, and uninstallation details (in English and Polish), see [docs/INSTALLATION.md](docs/INSTALLATION.md).

---

## Mandatory CSV Format

Every imported or exported CSV file uses **exactly three columns** with **fixed lowercase English headers**, regardless of interface language or lesson language pair:

```csv
no;native language;foreign language
1;Akcje;Shares
2;Aktywa;Assets
3;Płynność finansowa;Liquidity
4;Nieruchomość;Property
```

- **Encoding:** UTF-8 or UTF-8 with BOM.
- **Delimiters:** Semicolon (`;`) or comma (`,`) — auto-detected.
- **Limits:** Maximum 100 words per lesson (20+ words required for official 5+5 exams).
- **Sample file:** Try importing [`examples/finance_vocabulary_sample.csv`](examples/finance_vocabulary_sample.csv).

---

## Building from Source

Prerequisites: **Python 3.12 (64-bit)** and **Inno Setup 6** (for the Windows installer).

```powershell
# 1. Clone repository
git clone https://github.com/JPCON2003/NoviVoca.git
cd NoviVoca

# 2. Create virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 3. Run automated test suite (unit, integration, and UI tests)
.venv\Scripts\pytest.exe -v

# 4. Run directly from source
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m novivoca

# 5. Build standalone Windows executable (PyInstaller)
.venv\Scripts\python.exe scripts\build_exe.py

# 6. Build Windows Installer (output\NoviVoca_Setup_v1.1.0.exe + SHA256SUMS.txt)
.venv\Scripts\python.exe scripts\build_installer.py
```

---

## Privacy & Offline Guarantee

- All lessons, vocabulary entries, learning progress, exam records, statistics, and settings are stored locally in:
  `%LOCALAPPDATA%\NoviVoca\novivoca.db`
- NoviVoca contains **zero** telemetry, **zero** analytics beacons, **zero** advertising SDKs, and **zero** network calls during normal operation.
- Upgrading NoviVoca preserves your local database automatically; uninstalling never deletes your database without explicit confirmation.

---

## Versioning & Technologies

- **Versioning:** [Semantic Versioning 2.0.0](https://semver.org/) — see [`CHANGELOG.md`](CHANGELOG.md).
- **Technologies:**
  - Python 3.12
  - PySide6 (Qt 6) — desktop UI, HiDPI vector charts, ICU `QCollator` sorting
  - SQLite 3 (WAL mode, relational schema with 13 tables and versioned migrations)
  - Python Standard Library `csv`, `unicodedata`, `winsound`
  - `pytest` + `pytest-qt` — automated testing
  - PyInstaller & Inno Setup 6 — standalone packaging and Windows installer
  - GitHub Actions — continuous integration on Windows

---

## Documentation

- 🇵🇱 **[Polska instrukcja użytkowania](docs/USER_GUIDE_PL.md)**
- 🇬🇧 **[English User Guide](docs/USER_GUIDE_EN.md)**
- 🛠️ **[Technical Architecture](docs/ARCHITECTURE.md)**
- 📦 **[Installation & Update Guide](docs/INSTALLATION.md)**

---

## License

Copyright © 2026 JPCON2003 (NoviVoca). **All rights reserved.**  
NoviVoca is free to download and use for personal, non-commercial learning. Copying, modifying, redistributing, or commercial use of the source code, application name, or official branding without prior written permission is not permitted. See [`LICENSE`](LICENSE) for full terms.
