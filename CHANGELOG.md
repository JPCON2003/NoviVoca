# Changelog

All notable changes to **NoviVoca** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-12

### Added
- Complete offline Windows 11 desktop application for vocabulary learning in any language pair.
- **5+5 Mastery System**:
  - Stage 1 (Learning Mode): locale-aware alphabetical ordering, 5 consecutive correct answers per word, reset-to-start on error while resetting only the missed word's streak, automatic mastery graduation at 5/5.
  - Stage 2 (Exam Mode): 10 unique random words per exam with zero overlap between immediately consecutive exams, all-at-once submission, 5 consecutive 10/10 exams required to pass a lesson.
- Three-step lesson creation wizard with manual keyboard-friendly entry table and strict CSV import (`no;native language;foreign language`, UTF-8 / UTF-8-BOM, auto `;` or `,` delimiter, duplicate and row-level validation, 100-word cap, 20-word exam threshold).
- Lesson management view with search, status/language filters, sorting, editing with progress impact warnings, reset, non-destructive repeat of passed lessons, accepted alternative answers, and formula-safe CSV export.
- 40 predefined languages translated in Polish and English, custom "Other language" support, full Unicode and RTL (Arabic, Hebrew) support.
- Instant live Polish/English UI switching without restart.
- Light, Dark (`#080B10` exact official dark logotype surface), and Windows System themes with native Windows 11 dark titlebar support and instant live switching.
- Full local SQLite persistence (`%LOCALAPPDATA%\NoviVoca\`) with schema migrations, crash-safe automatic progress saving, in-progress exam resume, and verified backup/restore.
- Analytics dashboard (Statistics) with 15 KPI metrics, custom vector charts, hardest words ranking, exam history detail viewer, date/lesson/language/stage filtering, and active-only study timer.
- Optional subtle audio feedback for correct and incorrect answers.
- Automated unit, integration, and UI test suite (`pytest` + `pytest-qt`) and GitHub Actions CI workflow.
- Standalone Windows 11 64-bit installer (`NoviVoca_Setup_v1.0.0.exe`).
