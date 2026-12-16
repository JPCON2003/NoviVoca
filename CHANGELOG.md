# Changelog

All notable changes to **NoviVoca** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-16

### Added
- **Tests Tab (`Testy` / `Tests`)** placed directly between Home and My lessons, listing:
  1. **TEST - All words** (`TEST - Wszystkie słówka`) — 10 random words across all lessons with per-question lesson/language labels and zero overlap against the previous test.
  2. **TEST - Hardest words** (`TEST - Najtrudniejsze słówka`) — prioritizes words with the highest mistake count and lowest accuracy, automatically supplementing with least-practiced words when fewer than 10 mistaken words exist.
  3. **TEST - `<lesson name>`** — quick 10-word tests for every created lesson ordered chronologically (newest first), saving stats without affecting official 5+5 status.
- **Side-by-side Passed Lesson Actions:** Passed lessons now provide both **Repeat lesson** and **Generate test** (10 random words) buttons next to each other on the lesson completion screen, My lessons card, and Home card without revoking the Passed status.
- **In-App Update Notification & Direct Updater (`UpdateService` + `UpdateDialog`):**
  - Non-blocking background check against public GitHub Releases (`releases/latest`) with zero user telemetry and silent offline fallback.
  - Discrete sidebar notification badge (`Update vX.Y.Z`) and dedicated **Updates** section in Settings with manual check and auto-check toggle.
  - Automatic pre-update SQLite backup (`%LOCALAPPDATA%\NoviVoca\backups\pre_update_*.db`), streaming installer download with progress bar and **SHA-256** verification (`SHA256SUMS.txt`), plus Git source checkout update support.
- **Lesson Passing Rules Help (`?`):** Minimalist `?` icon buttons next to **My lessons** and **New lesson** opening a plain-language guide to the 5+5 mastery system in Polish and English.
- **Clipboard Paste (`Ctrl+V`) & `Delete` Shortcut** in the vocabulary editor table (supports 2-column tab/semicolon paste from Excel/Sheets/Notepad while respecting the 100-word cap).
- **Single-Instance Lock:** Launching NoviVoca a second time brings the existing window to front instead of opening duplicate processes.
- **SQLite Schema Migration `v1 → v2`:** Adds `practice_test_state` table for persistent zero-overlap tracking in Tests tab while preserving 100% of existing `v1.0.0` user data.
- Automatic **`SHA256SUMS.txt`** checksum generation during installer packaging.

### Changed
- **Answer Checking (`answer_checker.py`):** Completely case-insensitive (including Caps Lock and mixed casing) and ignores punctuation marks (periods, commas, exclamation/question marks, quotes, apostrophes, hyphens, etc.) while strictly preserving diacritics and rejecting typos or partial answers.
- **Stage 1 Learning Mode UX:** Added 350 ms double-Enter guard, prevented accidental Enter on an empty field from resetting a streak, and added an explicit **Don't know / Nie pamiętam** button.
- **Exam & Test UX:** Added live `Filled: X/10` progress counter pill and changed `Enter` on question 10 to move focus to the Submit button instead of prematurely submitting.
- **Unified Header Spacing:** Standardized exact `4 px` title-to-subtitle spacing across all tabs (including New lesson, Statistics, Settings, and Tests).
- **Polish Pluralization:** Natural Polish word-count inflection (`1 słówko`, `2–4 słówka`, `5+ słówek`).

### Fixed
- Fixed Polish typo `"Lekcja została ZDANIA!"` → `"Lekcja została ZDANA!"`.
- Converted UTC database timestamps to local system timezone when displaying lesson and exam dates.
- Automatically normalized reversed custom date ranges (`From > To`) in Statistics filters.
- Prevented transient stale widget overlap when dynamically rebuilding cards across live theme/language switches.

## [1.0.0] - 2026-12-12

### Added
- Complete offline Windows 11 desktop application for vocabulary learning in any language pair.
- **5+5 Mastery System** (Stage 1 Learning 5-in-a-row + Stage 2 Exam 5 × 10/10 with zero consecutive overlap).
- Three-step lesson creation wizard with manual keyboard-friendly table and strict CSV import/export (`no;native language;foreign language`).
- 40 predefined languages translated in Polish and English, custom "Other language" support, full Unicode and RTL (Arabic, Hebrew) support.
- Live Polish/English UI switching and Light, Dark (`#080B10`), and Windows System themes with native Windows 11 DWM titlebar styling.
- Local SQLite persistence (`%LOCALAPPDATA%\NoviVoca\`) with schema migrations, crash-safe autosave, unfinished exam resume, and verified backup/restore.
- Analytics dashboard (Statistics) with 15 KPIs, custom `QPainter` vector charts, hardest words ranking, exam history detail viewer, and active-only study timer.
- Optional subtle audio feedback, automated `pytest` + `pytest-qt` test suite, GitHub Actions CI, and standalone Windows 11 64-bit installer (`NoviVoca_Setup_v1.0.0.exe`).
