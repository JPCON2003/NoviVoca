# NoviVoca v1.0.0 — Technical Architecture

## 1. Modular Package Layout

```text
src/novivoca/
├── config/         # Domain constants & runtime/PyInstaller path resolution
├── models/         # Typed domain dataclasses (LessonSummary, VocabularyItem, ExamRecord, ...)
├── database/       # SQLite WAL connection, versioned migrations, data repositories
├── core/           # Pure business logic & services (zero Qt widget coupling)
│   ├── languages.py        # 40 predefined languages, RTL flags, custom language helper
│   ├── sorting.py          # Locale-aware QCollator sorting + deterministic Unicode fallback
│   ├── answer_checker.py   # Local NFC/whitespace/casefold validator preserving diacritics
│   ├── csv_service.py      # Strict CSV parser/validator & formula-safe exporter
│   ├── learning_engine.py  # Stage 1 (5-in-a-row) algorithm & practice mode
│   ├── exam_engine.py      # Stage 2 (5x 10/10) zero-overlap sampling & autosave
│   ├── lesson_service.py   # CRUD, Section 24 edit impact engine, filters/sorting
│   ├── stats_service.py    # 15 KPIs, chart datasets, hardest words, active time tracking
│   ├── backup_service.py   # SQLite Online Backup API & verified atomic restore
│   ├── sound_service.py    # Non-blocking subtle Windows WAV chimes
│   └── container.py        # Dependency injection container
├── i18n/           # Live Polish/English TranslationManager (zero-restart switching)
├── theme/          # Light/Dark/System palettes, QSS generator, Windows 11 DWM titlebar
└── ui/             # PySide6 MainWindow, splash, SVG icons, QPainter charts, views, dialogs
```

## 2. Relational SQLite Schema (13 Tables)

Database path: `%LOCALAPPDATA%\NoviVoca\novivoca.db` (`PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`).

| Table | Purpose |
|---|---|
| `schema_version` | Tracks applied schema migration versions for safe upgrades |
| `settings` | Key-value persistent preferences (UI language, default languages, theme, sounds, last active lesson) |
| `languages` | 40 seeded predefined languages (bilingual names, collation locales, RTL flags) + user custom languages |
| `lessons` | Lesson metadata (`uid`, `name`, `header`, source/target language FKs, timestamps) |
| `vocabulary` | Vocabulary rows (`uid`, `lesson_id`, `sort_order`, `native_text`, `foreign_text`) |
| `accepted_answers` | Optional alternative accepted answers per word (kept out of CSV format) |
| `word_progress` | Individual Stage 1 counter (`0..5`), `is_mastered`, `mastered_at`, lifetime correct/wrong counts |
| `lesson_progress` | Lesson status, `learning_completed`, `current_vocab_id`, `current_exam_streak`, `longest_exam_streak`, `ever_passed`, `passed_at`, `last_exam_vocab_ids` |
| `learning_sessions` | Active study time records strictly for Learning and Exam stages (paused on idle/minimize) |
| `answer_history` | Immutable audit log of every submitted answer (snapshots prompt/expected text for historical accuracy) |
| `exams` | Exam header (`exam_number`, `status` = `in_progress` \| `completed`, score, duration, `streak_after`) |
| `exam_questions` | Exact 10 questions of each exam (preserving order & text snapshots) |
| `exam_answers` | Live draft & graded user answers for each exam question (enables crash-safe resume) |

## 3. Visual Identity & Dark Surface Color Provenance

- The Dark Theme base canvas color **`#080B10`** was measured directly by pixel sampling the uniform background border of the official dark NoviVoca logotype (`assets/branding/logo_dark.png`).
- Elevated dark cards (`#0F141D`) and subtle surfaces (`#131924`) derive directly from `#080B10` to maintain clear hierarchy without heavy gradients or neon colors.
- On Windows 11, native title bars synchronize dynamically via Win32 `DwmSetWindowAttribute` (`DWMWA_USE_IMMERSIVE_DARK_MODE` and `DWMWA_CAPTION_COLOR`).

## 4. Security & Data Safety

- **Zero external network transmission:** Application performs zero network requests during normal operation.
- **CSV Formula Injection Mitigation:** Exported CSV cells beginning with `=`, `+`, `-`, `@`, `\t`, or `\r` are safely prefixed with `'` per OWASP CSV injection guidelines.
- **Atomic Persistence:** All state transitions execute inside `BEGIN IMMEDIATE` SQLite transactions.
- **Verified Backups:** `BackupService.validate_backup` checks the SQLite magic header, `PRAGMA integrity_check`, presence of all 13 required tables, and `schema_version` compatibility before allowing restore, and snapshots the current database automatically prior to replacing it.
