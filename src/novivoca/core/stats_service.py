"""Analytics, active study time tracking, Home dashboard, and filtered Statistics queries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from novivoca.config.constants import (
    SETTING_LAST_ACTIVE_LESSON_ID,
    STATUS_PASSED,
)
from novivoca.database.connection import Database, local_today_iso, utc_now_iso
from novivoca.database.repositories import LessonRepository, SettingsRepository
from novivoca.models.domain import (
    DailyStudyPoint,
    ExamRecord,
    HardestWordEntry,
    HomeSnapshot,
    LessonSummary,
    MasteryPoint,
    StatisticsSnapshot,
)


@dataclass
class StatsFilter:
    date_from: Optional[str] = None  # YYYY-MM-DD inclusive
    date_to: Optional[str] = None    # YYYY-MM-DD inclusive
    lesson_id: Optional[int] = None
    source_language_id: Optional[int] = None
    target_language_id: Optional[int] = None
    stage: Optional[str] = None      # None | 'learning' | 'exam'


class StatsService:
    """Tracks genuine active study sessions and computes real filtered statistics."""

    def __init__(
        self,
        db: Database,
        lesson_repo: LessonRepository,
        settings_repo: SettingsRepository,
    ) -> None:
        self.db = db
        self.lesson_repo = lesson_repo
        self.settings_repo = settings_repo

    # --- Active Study Time Recording (Learning & Exam modes ONLY) ---

    def start_study_session(self, lesson_id: int, stage: str) -> int:
        now = utc_now_iso()
        today = local_today_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO learning_sessions (lesson_id, stage, started_at, ended_at, active_seconds, study_date)
                VALUES (?, ?, ?, ?, 0, ?);
                """,
                (lesson_id, stage, now, now, today),
            )
            return int(cur.lastrowid)

    def add_active_seconds(self, session_id: int, seconds: int) -> None:
        if seconds <= 0:
            return
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE learning_sessions
                SET active_seconds = active_seconds + ?, ended_at = ?
                WHERE id = ?;
                """,
                (int(seconds), now, session_id),
            )

    def end_study_session(self, session_id: int) -> None:
        now = utc_now_iso()
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT active_seconds FROM learning_sessions WHERE id = ?;", (session_id,)
            ).fetchone()
            if row and int(row["active_seconds"]) == 0:
                conn.execute("DELETE FROM learning_sessions WHERE id = ?;", (session_id,))
            else:
                conn.execute(
                    "UPDATE learning_sessions SET ended_at = ? WHERE id = ?;",
                    (now, session_id),
                )

    # --- Home Dashboard Snapshot ---

    def _resolve_last_active_lesson(self) -> Optional[LessonSummary]:
        saved_id = self.settings_repo.get(SETTING_LAST_ACTIVE_LESSON_ID, "").strip()
        if saved_id.isdigit():
            found = self.lesson_repo.get_summary(int(saved_id))
            if found is not None:
                return found
        row = self.db.fetchone(
            """
            SELECT ls.id
            FROM lessons ls
            INNER JOIN lesson_progress lp ON lp.lesson_id = ls.id
            WHERE ls.last_opened_at IS NOT NULL OR lp.last_activity_at IS NOT NULL
            ORDER BY COALESCE(lp.last_activity_at, ls.last_opened_at) DESC
            LIMIT 1;
            """
        )
        if row:
            return self.lesson_repo.get_summary(int(row["id"]))
        return None

    def get_home_snapshot(self) -> HomeSnapshot:
        lessons = self.lesson_repo.list_summaries()
        total_lessons = len(lessons)
        passed_lessons = sum(1 for ls in lessons if ls.status == STATUS_PASSED)
        total_words = sum(ls.word_count for ls in lessons)
        mastered_words = sum(ls.mastered_count for ls in lessons)

        last_active = self._resolve_last_active_lesson()

        # Current week: Monday through Sunday (or last 7 days ending today)
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        week_dates = [(monday + timedelta(days=i)).isoformat() for i in range(7)]

        rows = self.db.fetchall(
            """
            SELECT study_date, COALESCE(SUM(active_seconds), 0) AS sec
            FROM learning_sessions
            WHERE study_date >= ? AND study_date <= ?
            GROUP BY study_date;
            """,
            (week_dates[0], week_dates[-1]),
        )
        by_date = {str(r["study_date"]): int(r["sec"]) for r in rows}
        weekly_daily = [DailyStudyPoint(d, by_date.get(d, 0)) for d in week_dates]
        weekly_active_seconds = sum(p.active_seconds for p in weekly_daily)

        ans_row = self.db.fetchone(
            """
            SELECT
                COUNT(*) AS total_ans,
                COALESCE(SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END), 0) AS correct_ans
            FROM answer_history;
            """
        )
        total_answers = int(ans_row["total_ans"]) if ans_row else 0
        correct_answers = int(ans_row["correct_ans"]) if ans_row else 0
        accuracy = round((correct_answers / total_answers) * 100.0, 1) if total_answers > 0 else 0.0

        return HomeSnapshot(
            total_lessons=total_lessons,
            passed_lessons=passed_lessons,
            total_words=total_words,
            mastered_words=mastered_words,
            last_active_lesson=last_active,
            weekly_active_seconds=weekly_active_seconds,
            overall_accuracy_percent=accuracy,
            total_answers=total_answers,
            weekly_daily_study=weekly_daily,
        )

    # --- Full Filtered Statistics Dashboard ---

    @staticmethod
    def _lesson_where(flt: StatsFilter, alias: str = "ls") -> tuple[list[str], list]:
        clauses: list[str] = []
        params: list = []
        if flt.lesson_id is not None:
            clauses.append(f"{alias}.id = ?")
            params.append(flt.lesson_id)
        if flt.source_language_id is not None:
            clauses.append(f"{alias}.source_language_id = ?")
            params.append(flt.source_language_id)
        if flt.target_language_id is not None:
            clauses.append(f"{alias}.target_language_id = ?")
            params.append(flt.target_language_id)
        return clauses, params

    @staticmethod
    def _date_where(flt: StatsFilter, col: str) -> tuple[list[str], list]:
        clauses: list[str] = []
        params: list = []
        if flt.date_from:
            clauses.append(f"{col} >= ?")
            params.append(flt.date_from)
        if flt.date_to:
            clauses.append(f"{col} <= ?")
            params.append(flt.date_to)
        return clauses, params

    @staticmethod
    def _join_where(clauses: list[str]) -> str:
        return ("WHERE " + " AND ".join(clauses)) if clauses else ""

    def get_statistics(self, flt: StatsFilter | None = None) -> StatisticsSnapshot:
        f = flt or StatsFilter()

        # 1. Filtered Lessons & Words counts
        ls_clauses, ls_params = self._lesson_where(f, "ls")
        ls_where = self._join_where(ls_clauses)

        ls_row = self.db.fetchone(
            f"""
            SELECT
                COUNT(*) AS total_lessons,
                COALESCE(SUM(CASE WHEN lp.status = '{STATUS_PASSED}' THEN 1 ELSE 0 END), 0) AS passed_lessons,
                COALESCE(MAX(lp.longest_exam_streak), 0) AS longest_streak
            FROM lessons ls
            INNER JOIN lesson_progress lp ON lp.lesson_id = ls.id
            {ls_where};
            """,
            tuple(ls_params),
        )
        total_lessons = int(ls_row["total_lessons"]) if ls_row else 0
        passed_lessons = int(ls_row["passed_lessons"]) if ls_row else 0
        longest_streak = int(ls_row["longest_streak"]) if ls_row else 0

        selected_streak: Optional[int] = None
        if f.lesson_id is not None:
            sr = self.db.fetchone(
                "SELECT current_exam_streak FROM lesson_progress WHERE lesson_id = ?;",
                (f.lesson_id,),
            )
            selected_streak = int(sr["current_exam_streak"]) if sr else 0

        word_row = self.db.fetchone(
            f"""
            SELECT
                COUNT(*) AS total_words,
                COALESCE(SUM(CASE WHEN wp.is_mastered = 1 THEN 1 ELSE 0 END), 0) AS mastered_words
            FROM vocabulary v
            INNER JOIN lessons ls ON ls.id = v.lesson_id
            LEFT JOIN word_progress wp ON wp.vocabulary_id = v.id
            {ls_where};
            """,
            tuple(ls_params),
        )
        total_words = int(word_row["total_words"]) if word_row else 0
        mastered_words = int(word_row["mastered_words"]) if word_row else 0

        # 2. Study time (daily + total)
        ses_clauses, ses_params = self._lesson_where(f, "ls")
        dc, dp = self._date_where(f, "s.study_date")
        ses_clauses.extend(dc)
        ses_params.extend(dp)
        if f.stage:
            ses_clauses.append("s.stage = ?")
            ses_params.append(f.stage)
        ses_where = self._join_where(ses_clauses)

        daily_rows = self.db.fetchall(
            f"""
            SELECT s.study_date, COALESCE(SUM(s.active_seconds), 0) AS sec
            FROM learning_sessions s
            INNER JOIN lessons ls ON ls.id = s.lesson_id
            {ses_where}
            GROUP BY s.study_date
            ORDER BY s.study_date ASC;
            """,
            tuple(ses_params),
        )
        daily_study = [DailyStudyPoint(str(r["study_date"]), int(r["sec"])) for r in daily_rows]
        total_active_seconds = sum(p.active_seconds for p in daily_study)

        # 3. Answers (total, correct, wrong, accuracy)
        ans_clauses, ans_params = self._lesson_where(f, "ls")
        dc, dp = self._date_where(f, "ah.answer_date")
        ans_clauses.extend(dc)
        ans_params.extend(dp)
        if f.stage:
            ans_clauses.append("ah.stage = ?")
            ans_params.append(f.stage)
        ans_where = self._join_where(ans_clauses)

        ans_row = self.db.fetchone(
            f"""
            SELECT
                COUNT(*) AS total_ans,
                COALESCE(SUM(CASE WHEN ah.is_correct = 1 THEN 1 ELSE 0 END), 0) AS correct_ans,
                COALESCE(SUM(CASE WHEN ah.is_correct = 0 THEN 1 ELSE 0 END), 0) AS wrong_ans
            FROM answer_history ah
            INNER JOIN lessons ls ON ls.id = ah.lesson_id
            {ans_where};
            """,
            tuple(ans_params),
        )
        total_answers = int(ans_row["total_ans"]) if ans_row else 0
        correct_answers = int(ans_row["correct_ans"]) if ans_row else 0
        wrong_answers = int(ans_row["wrong_ans"]) if ans_row else 0
        accuracy_percent = round((correct_answers / total_answers) * 100.0, 1) if total_answers > 0 else 0.0

        # 4. Active days (distinct dates across sessions, answers, or completed exams)
        active_dates: set[str] = {p.date_iso for p in daily_study if p.active_seconds > 0}
        ans_date_rows = self.db.fetchall(
            f"""
            SELECT DISTINCT ah.answer_date
            FROM answer_history ah
            INNER JOIN lessons ls ON ls.id = ah.lesson_id
            {ans_where};
            """,
            tuple(ans_params),
        )
        for r in ans_date_rows:
            active_dates.add(str(r["answer_date"]))

        # 5. Exams (filtered; empty if stage filter == 'learning')
        exam_history: list[ExamRecord] = []
        completed_exams = 0
        perfect_exams = 0
        avg_exam_score = 0.0
        if f.stage != "learning":
            ex_clauses, ex_params = self._lesson_where(f, "ls")
            dc, dp = self._date_where(f, "e.exam_date")
            ex_clauses.extend(dc)
            ex_params.extend(dp)
            ex_clauses.append("e.status = 'completed'")
            ex_where = self._join_where(ex_clauses)

            ex_rows = self.db.fetchall(
                f"""
                SELECT e.*, ls.name AS lesson_name
                FROM exams e
                INNER JOIN lessons ls ON ls.id = e.lesson_id
                {ex_where}
                ORDER BY e.completed_at ASC, e.id ASC;
                """,
                tuple(ex_params),
            )
            for r in ex_rows:
                rec = ExamRecord(
                    id=int(r["id"]),
                    lesson_id=int(r["lesson_id"]),
                    lesson_name=str(r["lesson_name"]),
                    exam_number=int(r["exam_number"]),
                    status=str(r["status"]),
                    started_at=str(r["started_at"]),
                    completed_at=r["completed_at"],
                    duration_seconds=int(r["duration_seconds"]),
                    total_questions=int(r["total_questions"]),
                    correct_count=int(r["correct_count"]),
                    wrong_count=int(r["wrong_count"]),
                    score_percent=float(r["score_percent"]),
                    passed=bool(r["passed"]),
                    streak_after=int(r["streak_after"]),
                )
                exam_history.append(rec)
                active_dates.add(str(r["exam_date"]))

            completed_exams = len(exam_history)
            perfect_exams = sum(1 for e in exam_history if e.passed)
            if completed_exams > 0:
                avg_exam_score = round(
                    sum(e.score_percent for e in exam_history) / completed_exams, 1
                )

        # 6. Mastery timeline (cumulative mastered words by date)
        mast_clauses, mast_params = self._lesson_where(f, "ls")
        mast_clauses.append("wp.is_mastered = 1")
        mast_clauses.append("wp.mastered_at IS NOT NULL")
        dc_m, dp_m = self._date_where(f, "SUBSTR(wp.mastered_at, 1, 10)")
        mast_clauses.extend(dc_m)
        mast_params.extend(dp_m)
        mast_where = self._join_where(mast_clauses)

        mast_rows = self.db.fetchall(
            f"""
            SELECT SUBSTR(wp.mastered_at, 1, 10) AS m_date, COUNT(*) AS cnt
            FROM word_progress wp
            INNER JOIN lessons ls ON ls.id = wp.lesson_id
            {mast_where}
            GROUP BY SUBSTR(wp.mastered_at, 1, 10)
            ORDER BY m_date ASC;
            """,
            tuple(mast_params),
        )
        mastery_timeline: list[MasteryPoint] = []
        running = 0
        for r in mast_rows:
            running += int(r["cnt"])
            mastery_timeline.append(MasteryPoint(str(r["m_date"]), running))

        # 7. Hardest words ranking (STRICTLY grouped by vocabulary_id — NEVER merges across lessons/languages!)
        hw_clauses = list(ans_clauses)
        hw_params = list(ans_params)
        hw_clauses.append("ah.vocabulary_id IS NOT NULL")
        hw_where = self._join_where(hw_clauses)

        hw_rows = self.db.fetchall(
            f"""
            SELECT
                v.id AS vocabulary_id,
                ls.id AS lesson_id,
                ls.name AS lesson_name,
                v.native_text,
                v.foreign_text,
                src.code AS src_code,
                dst.code AS dst_code,
                SUM(CASE WHEN ah.is_correct = 1 THEN 1 ELSE 0 END) AS c_cnt,
                SUM(CASE WHEN ah.is_correct = 0 THEN 1 ELSE 0 END) AS w_cnt,
                COUNT(*) AS total_cnt
            FROM answer_history ah
            INNER JOIN vocabulary v ON v.id = ah.vocabulary_id
            INNER JOIN lessons ls ON ls.id = v.lesson_id
            INNER JOIN languages src ON src.id = ls.source_language_id
            INNER JOIN languages dst ON dst.id = ls.target_language_id
            {hw_where}
            GROUP BY v.id
            HAVING w_cnt > 0
            ORDER BY w_cnt DESC, (CAST(c_cnt AS REAL) / total_cnt) ASC, total_cnt DESC
            LIMIT 50;
            """,
            tuple(hw_params),
        )
        hardest_words: list[HardestWordEntry] = []
        for r in hw_rows:
            c_cnt = int(r["c_cnt"])
            w_cnt = int(r["w_cnt"])
            tot = int(r["total_cnt"])
            acc = round((c_cnt / tot) * 100.0, 1) if tot > 0 else 0.0
            hardest_words.append(
                HardestWordEntry(
                    vocabulary_id=int(r["vocabulary_id"]),
                    lesson_id=int(r["lesson_id"]),
                    lesson_name=str(r["lesson_name"]),
                    native_text=str(r["native_text"]),
                    foreign_text=str(r["foreign_text"]),
                    source_lang_code=str(r["src_code"]),
                    target_lang_code=str(r["dst_code"]),
                    correct_count=c_cnt,
                    wrong_count=w_cnt,
                    total_attempts=tot,
                    accuracy_percent=acc,
                )
            )

        return StatisticsSnapshot(
            total_active_seconds=total_active_seconds,
            total_lessons=total_lessons,
            passed_lessons=passed_lessons,
            total_words=total_words,
            mastered_words=mastered_words,
            total_answers=total_answers,
            correct_answers=correct_answers,
            wrong_answers=wrong_answers,
            accuracy_percent=accuracy_percent,
            completed_exams=completed_exams,
            perfect_exams=perfect_exams,
            average_exam_score=avg_exam_score,
            selected_lesson_exam_streak=selected_streak,
            longest_exam_streak=longest_streak,
            active_days=len(active_dates),
            daily_study=daily_study,
            exam_history=exam_history,
            mastery_timeline=mastery_timeline,
            hardest_words=hardest_words,
        )
