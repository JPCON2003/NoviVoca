# NoviVoca v1.0.0 — User Guide (English)

**NoviVoca — Learn. Practice. Master.** is a standalone, 100% offline Windows 11 desktop application for systematic vocabulary mastery in any language pair.

---

## 1. Main Navigation

The left sidebar contains five core views:

- **Home** — overview of your progress (4 KPIs, resume your last active lesson, weekly study time & accuracy bar chart).
- **My lessons** — manage all lessons with instant search, status & language filters, 6 sort options, vocabulary inspection, editing, CSV export, reset, repeat, and delete.
- **New lesson** — 3-step lesson creation wizard supporting manual entry and strict CSV import.
- **Statistics** — analytics dashboard with 15 KPI metrics, 4 interactive charts, hardest words ranking, exam history detail viewer, and comprehensive filters.
- **Settings** — live Polish/English language switch, default lesson languages, Light/Dark/System theme, optional sounds, and verified SQLite backup/restore.

---

## 2. Creating a Lesson

1. **Step 1 — Lesson information:** Enter a lesson name, optional header (defaults to "Vocabulary"), and source/target languages (choose from 40 predefined languages or select **Other language** to type any custom language; source and target cannot be identical).
2. **Step 2 — Add vocabulary:**
   - **Manual entry:** Type into the `no | native language | foreign language` table. Press `Tab` to move across cells and `Enter` in the last column to quickly insert a new row.
   - **Import CSV:** Drag and drop a `.csv` file or browse from disk, or download a blank CSV template. Review and edit entries directly in the table before saving.
   - Maximum **100 words** per lesson. Lessons with **fewer than 20 words** are saved as drafts; official 5+5 progression requires at least 20 words so two consecutive 10-word exams share zero words.
3. **Step 3 — Summary:** Review all entries and click **Create lesson**.

---

## 3. The 5+5 Mastery System

### Stage 1 — Learning Mode
- Words are sorted alphabetically according to the source language's collation rules.
- Type each translation from memory and press **Enter**.
- **Correct:** increases that word's counter (`0/5 → 5/5`) and advances to the next unmastered word.
- **Incorrect:** displays the correct translation, resets **only that word's** counter to `0/5`, and returns you to the start of the unmastered list.
- At `5/5`, a word becomes **Mastered** and leaves Stage 1 repetitions (remaining available for Stage 2 exams).
- Completing all words to `5/5` unlocks Stage 2.

### Stage 2 — Exam Mode
- Draws **10 distinct random words** from the full lesson with **zero overlap** against the immediately preceding exam.
- Fill all 10 answers before clicking **Finish and check test**. Unfinished exams auto-save draft answers and resume automatically if you close the application.
- Passing the lesson requires **5 consecutive `10/10` exams**. Any score below `10/10` resets the exam streak to `0/5` without resetting Stage 1.

---

## 4. Answer Checking & Optional Accepted Answers

Answers are checked locally: case and redundant spaces are ignored while diacritics and exact spelling are enforced (no typo guessing or article stripping). You can configure additional accepted translations for any word under **My lessons → Vocabulary → Manage accepted answers** without modifying CSV structure.

---

## 5. Backups & Local Storage

All data is stored locally in `%LOCALAPPDATA%\NoviVoca\novivoca.db`. Use **Settings → Create backup** and **Restore backup** to export or recover verified database backups at any time.
