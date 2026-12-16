"""Domain data models for NoviVoca."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from novivoca.config.constants import MIN_WORDS_FOR_OFFICIAL_STUDY


@dataclass(frozen=True)
class Language:
    id: int
    code: str
    name_pl: str
    name_en: str
    is_custom: bool = False
    is_rtl: bool = False
    collation_locale: str = ""

    def display_name(self, ui_lang: str) -> str:
        if self.is_custom:
            return self.name_pl or self.name_en
        return self.name_pl if ui_lang == "pl" else self.name_en


@dataclass
class AcceptedAnswer:
    id: int
    vocabulary_id: int
    answer_text: str
    created_at: str


@dataclass
class VocabularyItem:
    id: int
    uid: str
    lesson_id: int
    sort_order: int
    native_text: str
    foreign_text: str
    created_at: str
    updated_at: str
    consecutive_correct: int = 0
    is_mastered: bool = False
    total_correct: int = 0
    total_wrong: int = 0
    mastered_at: Optional[str] = None
    last_answered_at: Optional[str] = None
    accepted_answers: list[AcceptedAnswer] = field(default_factory=list)


@dataclass
class LessonSummary:
    id: int
    uid: str
    name: str
    header: str
    source_language: Language
    target_language: Language
    word_count: int
    mastered_count: int
    status: str
    learning_completed: bool
    current_exam_streak: int
    longest_exam_streak: int
    ever_passed: bool
    created_at: str
    updated_at: str
    last_opened_at: Optional[str]
    last_activity_at: Optional[str]
    passed_at: Optional[str]
    has_in_progress_exam: bool = False

    @property
    def is_draft(self) -> bool:
        return self.word_count < MIN_WORDS_FOR_OFFICIAL_STUDY

    @property
    def learning_percent(self) -> float:
        if self.word_count <= 0:
            return 0.0
        return round((self.mastered_count / self.word_count) * 100.0, 1)


@dataclass
class LearningState:
    lesson: LessonSummary
    unmastered_words: list[VocabularyItem]
    current_word: Optional[VocabularyItem]
    mastered_count: int
    total_words: int
    remaining_count: int
    lesson_correct_answers: int
    lesson_wrong_answers: int
    learning_completed: bool
    is_practice_mode: bool = False

    @property
    def mastery_percent(self) -> float:
        if self.total_words <= 0:
            return 0.0
        return round((self.mastered_count / self.total_words) * 100.0, 1)


@dataclass
class LearningSubmitResult:
    word: VocabularyItem
    user_answer: str
    expected_answer: str
    accepted_alternatives: list[str]
    is_correct: bool
    new_consecutive: int
    just_mastered: bool
    stage_completed: bool
    reset_to_start: bool
    next_state: LearningState


@dataclass
class ExamQuestionItem:
    id: int
    exam_id: int
    vocabulary_id: Optional[int]
    question_order: int
    prompt_text: str
    expected_text: str
    user_answer: str = ""
    is_correct: Optional[bool] = None
    accepted_alternatives: list[str] = field(default_factory=list)


@dataclass
class ExamRecord:
    id: int
    lesson_id: int
    lesson_name: str
    exam_number: int
    status: str  # 'in_progress' | 'completed'
    started_at: str
    completed_at: Optional[str]
    duration_seconds: int
    total_questions: int
    correct_count: int
    wrong_count: int
    score_percent: float
    passed: bool
    streak_after: int
    questions: list[ExamQuestionItem] = field(default_factory=list)


@dataclass
class ExamSubmitResult:
    exam: ExamRecord
    current_streak: int
    longest_streak: int
    lesson_just_passed: bool
    lesson_status: str


@dataclass
class HardestWordEntry:
    vocabulary_id: int
    lesson_id: int
    lesson_name: str
    native_text: str
    foreign_text: str
    source_lang_code: str
    target_lang_code: str
    correct_count: int
    wrong_count: int
    total_attempts: int
    accuracy_percent: float


@dataclass
class DailyStudyPoint:
    date_iso: str
    active_seconds: int


@dataclass
class MasteryPoint:
    date_iso: str
    cumulative_mastered: int


@dataclass
class StatisticsSnapshot:
    total_active_seconds: int
    total_lessons: int
    passed_lessons: int
    total_words: int
    mastered_words: int
    total_answers: int
    correct_answers: int
    wrong_answers: int
    accuracy_percent: float
    completed_exams: int
    perfect_exams: int
    average_exam_score: float
    selected_lesson_exam_streak: Optional[int]
    longest_exam_streak: int
    active_days: int
    daily_study: list[DailyStudyPoint]
    exam_history: list[ExamRecord]
    mastery_timeline: list[MasteryPoint]
    hardest_words: list[HardestWordEntry]


@dataclass
class HomeSnapshot:
    total_lessons: int
    passed_lessons: int
    total_words: int
    mastered_words: int
    last_active_lesson: Optional[LessonSummary]
    weekly_active_seconds: int
    overall_accuracy_percent: float
    total_answers: int
    weekly_daily_study: list[DailyStudyPoint]


@dataclass
class PracticeTestQuestion:
    question_order: int
    vocabulary_id: int
    lesson_id: int
    lesson_name: str
    source_language: Language
    target_language: Language
    prompt_text: str
    expected_text: str
    accepted_alternatives: list[str] = field(default_factory=list)
    user_answer: str = ""
    is_correct: Optional[bool] = None


@dataclass
class PracticeTestRecord:
    mode_key: str  # 'all_words' | 'hardest_words' | 'lesson:<id>'
    mode_kind: str  # 'all_words' | 'hardest_words' | 'lesson'
    lesson_id: Optional[int]
    lesson_name: Optional[str]
    questions: list[PracticeTestQuestion] = field(default_factory=list)
    duration_seconds: int = 0
    correct_count: int = 0
    wrong_count: int = 0
    score_percent: float = 0.0
    is_graded: bool = False
    hardest_mistaken_count: int = 0
    hardest_supplemented: bool = False


@dataclass(frozen=True)
class UpdateInfo:
    current_version: str
    latest_version: str
    tag_name: str
    release_name: str
    release_notes: str
    release_url: str
    installer_name: str = ""
    installer_url: str = ""
    installer_size: int = 0
    checksums_url: str = ""
    published_at: str = ""


@dataclass(frozen=True)
class UpdateCheckResult:
    status: str  # 'update_available' | 'up_to_date' | 'offline' | 'error'
    info: Optional[UpdateInfo] = None
    error_detail: str = ""
