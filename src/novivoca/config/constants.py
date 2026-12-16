"""Application-wide domain constants for NoviVoca."""

from __future__ import annotations

# Lesson & 5+5 Mastery System rules
MAX_WORDS_PER_LESSON = 100
MIN_WORDS_FOR_OFFICIAL_STUDY = 20  # Guarantees two consecutive 10-word exams share zero words
REQUIRED_CONSECUTIVE_LEARNING = 5  # Stage 1: 5 consecutive correct answers per word
EXAM_QUESTION_COUNT = 10           # Stage 2: 10 unique random words per exam
REQUIRED_CONSECUTIVE_EXAMS = 5     # Stage 2: 5 consecutive 10/10 exams to pass a lesson

# Mandatory CSV headers (always lowercase English, exact order)
CSV_HEADERS = ("no", "native language", "foreign language")

# Lesson statuses
STATUS_NOT_STARTED = "not_started"
STATUS_LEARNING = "learning_in_progress"
STATUS_EXAM = "exam_in_progress"
STATUS_PASSED = "passed"

ALL_LESSON_STATUSES = (
    STATUS_NOT_STARTED,
    STATUS_LEARNING,
    STATUS_EXAM,
    STATUS_PASSED,
)

# Study stages
STAGE_LEARNING = "learning"
STAGE_EXAM = "exam"

# Settings keys & defaults
SETTING_UI_LANGUAGE = "ui_language"
SETTING_DEFAULT_NATIVE_LANG = "default_native_language_code"
SETTING_DEFAULT_FOREIGN_LANG = "default_foreign_language_code"
SETTING_THEME = "theme"
SETTING_SOUNDS_ENABLED = "sounds_enabled"
SETTING_LAST_ACTIVE_LESSON_ID = "last_active_lesson_id"
SETTING_AUTO_CHECK_UPDATES = "auto_check_updates"
SETTING_SKIPPED_UPDATE_VERSION = "skipped_update_version"

DEFAULT_SETTINGS: dict[str, str] = {
    SETTING_UI_LANGUAGE: "pl",
    SETTING_DEFAULT_NATIVE_LANG: "pl",
    SETTING_DEFAULT_FOREIGN_LANG: "en",
    SETTING_THEME: "system",
    SETTING_SOUNDS_ENABLED: "true",
    SETTING_LAST_ACTIVE_LESSON_ID: "",
    SETTING_AUTO_CHECK_UPDATES: "true",
    SETTING_SKIPPED_UPDATE_VERSION: "",
}

# Active study timer inactivity threshold (seconds)
IDLE_TIMEOUT_SECONDS = 180

# Exact dark theme base color measured directly from the official dark NoviVoca logotype
DARK_LOGO_BASE_HEX = "#080B10"
