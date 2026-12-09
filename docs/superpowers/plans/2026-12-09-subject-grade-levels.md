# Subject Grade Levels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a Student work at a different Grade Level in one Subject (an optional Subject Grade Level), and make every Audience check use that effective Grade Level.

**Architecture:**
- A new `student_subject_grade_levels` table holds at most one Grade Level per (Student, Subject). It is exposed as a list on the Student API resource and written as a whole-list replace.
- One pure function picks the effective Grade Level. The Score check and the Grade service call it in the backend, and `assignmentAppliesToStudent` calls it in the frontend.
- The pure grade module (`app/domain/grades.py`) does not change.

**Tech Stack:** FastAPI, SQLAlchemy 2.0, Alembic, Pydantic 2, pytest, React 19, TanStack Query, Vitest, Testing Library.

**Spec:** `docs/superpowers/specs/2026-12-09-subject-grade-levels-design.md`

## Global Constraints

- Branch `subject-grade-levels`, in the worktree `/Users/drew.pearce/personal/repos/gradebook/.worktrees/gradebook-next-steps-aa06d6`.
- Domain words, verbatim from `CONTEXT.md` plus the spec: **Student, Subject, Grade Level, Subject Grade Level, Audience, Score, Grade**. Never "override" or "exception" in code names or UI copy.
- A Subject Grade Level is optional. With none, a Subject uses the Student's Grade Level.
- A Subject Grade Level equal to the Student's Grade Level is never stored. The API drops it silently, without a 422.
- Scores are never deleted when a Subject Grade Level changes.
- Every Grade Level and Subject must belong to the Student's Class. Otherwise the API returns 422.
- Backend gates (from `backend/`, with `DATABASE_URL=postgresql+psycopg://gradebook:gradebook@localhost:5432/gradebook_test`): `uv run ruff check`, `uv run ruff format --check`, `uv run pyright` (strict, 0 errors), `uv run pytest -q`, `uv run alembic upgrade head && uv run alembic check && uv run alembic downgrade base && uv run alembic upgrade head`.
- Frontend gates (from `frontend/`): `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test`, `npm run build`.
- Contract: after any schema change, run `uv run python scripts/export_openapi.py ../frontend/openapi.json` and then `npm run gen:api`. Commit both files.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Home Grade Level changed in the same PATCH as the list.** A row equal to the *new* home level is dropped. A row equal to the *old* one is kept. Pinned in Task 2.
2. **`subject_grade_levels: null` in a PATCH.** It must return 422, not clear the list silently. Only `[]` clears it. Pinned in Task 2.
3. **A Subject Grade Level whose Subject was deleted.** It disappears from the API, and the roster marker and dialog summary never show an unknown Subject. Pinned in Task 2 (cascade) and Task 5 (summary skips unknown ids).
4. **Changing a stored Subject Grade Level directly (Math→2nd, then Math→3rd) and re-sending an identical list.** Both must return 200 with the new list, never a 409 from the composite PK. Pinned in Task 2.
5. **The Grades tag and the score-entry tag** show the effective Grade Level for the *current* Subject, not the home one. Pinned in Task 4.

---

### Task 1: Effective Grade Level (pure, backend)

**Files:**
- Modify: `backend/app/domain/audience.py`
- Test: `backend/tests/domain/test_audience.py`

**Interfaces:**
- Produces: `effective_grade_level(grade_level_id: UUID, subject_grade_levels: Mapping[UUID, UUID], subject_id: UUID) -> UUID`. The map is `{subject_id: grade_level_id}`.

- [ ] **Step 1: Write failing tests** in `test_audience.py`:
  - `test_effective_grade_level_uses_subject_grade_level_when_set`: `effective_grade_level(home, {reading: second}, reading) == second`
  - `test_effective_grade_level_falls_back_to_grade_level`: `effective_grade_level(home, {reading: second}, writing) == home`, and with `{}` it returns `home`
- [ ] **Step 2:** Run `uv run pytest tests/domain/test_audience.py -q`. Expect a FAIL (ImportError).
- [ ] **Step 3:** Implement it as a one-line `.get(subject_id, grade_level_id)`. Its docstring cites the spec's definition of Subject Grade Level.
- [ ] **Step 4:** Run the tests again. Expect PASS.
- [ ] **Step 5:** Commit: "Add effective_grade_level (#46)".

### Task 2: Store and edit Subject Grade Levels (model, migration, API)

**Files:**
- Modify: `backend/app/models/roster.py` (new model `StudentSubjectGradeLevel`, relationship on `Student`)
- Modify: `backend/app/models/__init__.py` (export it)
- Create: `backend/migrations/versions/<rev>_student_subject_grade_levels.py` (down_revision `5f1c2a9d7e44`)
- Modify: `backend/app/schemas/roster.py`
- Modify: `backend/app/api/routers/students.py`
- Modify: `backend/app/api/routers/classes.py` (`delete_grade_level`, about line 180)
- Regenerate: `frontend/openapi.json` and `frontend/src/api/schema.d.ts`
- Test: `backend/tests/api/test_api.py`

**Interfaces:**
- Produces, in the DB: table `student_subject_grade_levels(student_id FK students ON DELETE CASCADE, subject_id FK subjects ON DELETE CASCADE, grade_level_id FK grade_levels)` with PK `(student_id, subject_id)`. No `ON DELETE` on `grade_level_id`, because the API blocks the delete instead.
- Produces, on the ORM:
  - `Student.subject_grade_levels: Mapped[list[StudentSubjectGradeLevel]]`
  - `lazy="selectin"`, `cascade="all, delete-orphan"`, `passive_deletes=True`, `order_by` given as a string or lambda (the child class is defined after `Student`)
  - `StudentSubjectGradeLevel` has `student_id`, `subject_id`, `grade_level_id`
- Produces, in the API:
  - `SubjectGradeLevel(BaseModel): subject_id: UUID, grade_level_id: UUID`, with `model_config = ConfigDict(from_attributes=True)`
  - `StudentRead.subject_grade_levels: list[SubjectGradeLevel]` (`from_attributes`)
  - `StudentCreate.subject_grade_levels: list[SubjectGradeLevel] = []`
  - `StudentUpdate.subject_grade_levels: list[SubjectGradeLevel] | None = None`. Absent means unchanged. An explicit `null` gives 422. A list replaces the whole set.
- Produces, as a helper in `students.py`: `_set_subject_grade_levels(session, student: Student, rows: list[SubjectGradeLevel]) -> None`.
  1. It validates the rows.
  2. It drops rows equal to `student.grade_level_id`.
  3. It **diffs by `subject_id` in place**: it updates `grade_level_id` on existing objects, removes the missing ones, and appends the new ones through the relationship. It never sets `student_id` by hand, because the id is `None` before the first flush on create. It never relies on SQLAlchemy's delete+insert row switch for the composite PK.

- [ ] **Step 1: Write failing API tests.** Use `_mixed_audience_setup` and add a second Subject "Writing" where needed.
  - `test_student_starts_with_no_subject_grade_levels`: GET student → `subject_grade_levels == []`.
  - `test_create_student_with_subject_grade_level`: POST with `[{"subject_id": math, "grade_level_id": second}]` and home `first` → returned as given.
  - `test_patch_replaces_subject_grade_levels`: set Math→2nd. PATCH `[]` → empty. PATCH Math→2nd again → one row.
  - `test_patch_changes_stored_subject_grade_level_directly`: add a third Grade Level "3rd". PATCH Math→2nd, then immediately Math→3rd → 200 and `[{math, third}]`. Re-PATCH the identical list → 200, unchanged.
  - `test_unknown_ids_are_422`: a random `subject_id`, and a random `grade_level_id` → 422, not 409. Use the batch "missing ids" pattern from `_resolve_audience` (`coursework.py:141`).
  - `test_deleting_student_or_class_with_subject_grade_levels`: give Alice Math→2nd. DELETE Alice → 204. In a fresh setup, give Alice Math→2nd and DELETE the Class → 204.
  - `test_subject_grade_level_equal_to_grade_level_is_dropped`: Alice (1st), PATCH Math→1st → `[]`, status 200.
  - `test_changing_grade_level_drops_now_equal_rows`: Alice 1st with Math→2nd. PATCH `grade_level_id=second` → `[]`. Then Bob 2nd with Math→1st, and PATCH `{"grade_level_id": first, "subject_grade_levels": [{math: second}]}` → `[{math, second}]`.
  - `test_null_subject_grade_levels_is_422`: PATCH `{"subject_grade_levels": null}` → 422.
  - `test_subject_grade_level_from_other_class_is_422`: one test each for a Subject and a Grade Level from another Class → 422.
  - `test_duplicate_subject_is_422`: two rows for Math → 422.
  - `test_deleting_subject_removes_subject_grade_levels`: DELETE Math → Alice's list is `[]`.
  - `test_deleting_referenced_grade_level_is_409`: a third Grade Level "3rd" used only as a Subject Grade Level → DELETE → 409, with detail mentioning the subject grade level.
- [ ] **Step 2:** Run `uv run pytest tests/api/test_api.py -q -k subject_grade_level`. Expect FAIL.
- [ ] **Step 3:** Implement the model, the relationship and the migration (create and drop table only, autogenerate-style with `op.f` names). Confirm `uv run alembic check` is clean.
  - The `grade_level_id` FK has **no `ondelete`** (NO ACTION). Do **not** use RESTRICT: Postgres checks NO ACTION at the end of the statement, so the cascading Class delete still works. RESTRICT would break it.
- [ ] **Step 4:** Implement the schemas and `_set_subject_grade_levels`. Call it from `create_student` and from `update_student` when the key is present in `model_dump(exclude_unset=True)`.
  - **Pop it before `apply_patch`.** `apply_patch` looks up `columns[field]`, so an unpopped list is a KeyError and a 500.
  - Apply `grade_level_id` first, so the drop rule uses the new home level.
  - An explicit `null` → 422, through an `is None` check. This deliberately differs from the Audience PATCH, which treats `null` as `[]`. Note it in a comment.
  - **Drop rule when only `grade_level_id` changes:** remove the rows equal to the new level.
- [ ] **Step 5:** In `delete_grade_level`, add a third guard. If any `StudentSubjectGradeLevel.grade_level_id == grade_level_id`, return 409 with "Cannot delete a grade level that a student uses for a subject; change it first."
- [ ] **Step 6:** Run the whole backend gate. Expect PASS. Regenerate the contract.
- [ ] **Step 7:** Commit: "Store Subject Grade Levels on Students (#46)".

### Task 3: Use the effective Grade Level for Scores and Grades

**Files:**
- Modify: `backend/app/api/routers/scores.py:50`
- Modify: `backend/app/services/grades.py:163` and `:178`
- Test: `backend/tests/api/test_api.py`

**Interfaces:**
- Consumes: `effective_grade_level` (Task 1) and `Student.subject_grade_levels` (Task 2).
- Produces: nothing new. The behavior changes only for Students with a Subject Grade Level.

- [ ] **Step 1: Write failing tests.** Setup: `_mixed_audience_setup` plus a "Writing" Subject with a 2nd-only Assignment. **Also create a 1st-only Math Assignment.** `_mixed_audience_setup` has none. Alice (1st) gets Math→2nd.
  - `test_subject_grade_level_allows_scoring_other_level_in_that_subject`: `_score(alice, hw2)` → 200. HW2 is a 2nd-only Math Assignment.
  - `test_subject_grade_level_does_not_apply_to_other_subjects`: `_score(alice, writing_2nd_only)` → 422.
  - `test_subject_grade_level_excludes_home_level_only_assignments`: a 1st-only Math Assignment → 422 for Alice.
  - `test_grade_uses_subject_grade_level`: with HW2 scored, Alice's Math Grade counts HW2 and not the 1st-only Assignment. Assert the Homework category percent. The roster grades for Alice equal the single-student Grade.
  - `test_switching_subject_grade_level_back_restores_grade`: record Alice's Math Grade, set Math→2nd and score HW2, clear the list, and the Grade equals the original. The HW2 Score is still stored (`GET .../scores` includes it).
- [ ] **Step 2:** Run the tests. Expect FAIL.
- [ ] **Step 3:** In both places, pass `effective_grade_level(student.grade_level_id, {r.subject_id: r.grade_level_id for r in student.subject_grade_levels}, <subject_id>)`. In `scores.py`, `<subject_id>` is `assignment.subject_id`. In `grades.py`, it is `subject.id`.
- [ ] **Step 4:** Run the backend gate. Expect PASS.
- [ ] **Step 5:** Commit: "Use the effective Grade Level for Scores and Grades (#46)".

### Task 4: Effective Grade Level in the frontend Audience check and tags

**Files:**
- Modify: `frontend/src/lib/audience.ts`, `frontend/src/lib/audience.test.ts`
- Modify: `frontend/src/test/builders.ts` (`student()` default `subject_grade_levels: []`)
- Modify: `frontend/src/components/scores/ScoreEntryList.tsx:183`, `frontend/src/components/grades/SubjectGrades.tsx:231`

**Interfaces:**
- Consumes: the regenerated `StudentRead.subject_grade_levels` (Task 2).
- Produces:
  - `effectiveGradeLevelId(student: StudentRead, subjectId: string): string`
  - `assignmentAppliesToStudent(student, assignment)`, with an unchanged signature, now uses `effectiveGradeLevelId(student, assignment.subject_id)`.

- [ ] **Step 1: Write failing tests** in `audience.test.ts`:
  - `effectiveGradeLevelId` returns the Subject Grade Level for that Subject, and the Grade Level for another Subject.
  - `assignmentAppliesToStudent` is true for a `['gl-2']` Assignment in Subject `sub-r` when the Student has `{subject_id: 'sub-r', grade_level_id: 'gl-2'}` and home `gl-1`. It is false for the same Assignment in `sub-w`.
- [ ] **Step 2:** Run `npm test -- audience`. Expect FAIL.
- [ ] **Step 3:** Implement both. Then change the tag sites to `gradeLevelName(effectiveGradeLevelId(student, subjectId))`. Both components already receive `subjectId`.
- [ ] **Step 4:** Add a test to `SubjectGrades.test.tsx`: a Student with a Subject Grade Level shows the effective level's name as `gradeLevelLabel`.
- [ ] **Step 5:** Run the frontend gate. Expect PASS.
- [ ] **Step 6:** Commit: "Use the effective Grade Level in the frontend (#46)".

### Task 5: Set Subject Grade Levels in the student dialog; roster marker

**Files:**
- Create: `frontend/src/components/setup/SubjectGradeLevelsField.tsx` (+ `.test.tsx`)
- Modify: `frontend/src/components/setup/RosterSection.tsx` (`StudentDialog`, list rows, plus `useSubjects(classId)`)

**Interfaces:**
- Consumes: `useSubjects(classId)` from `@/api/subjects` and `SubjectGradeLevel` from the generated schema.
- Produces: `SubjectGradeLevelsField({ subjects, gradeLevels, homeGradeLevelId, value, onChange }: { subjects: Subject[]; gradeLevels: GradeLevel[]; homeGradeLevelId: string; value: SubjectGradeLevel[]; onChange: (next: SubjectGradeLevel[]) => void })`. It is a controlled component that owns only its open/closed state.

Behavior (copy is exact, from the spec):
- It renders nothing when `gradeLevels.length < 2` or `subjects.length === 0`.
- Collapsed with an empty value: a link-style button "Different grade level for a subject?".
- Collapsed with rows: "Reading: 2nd, Writing: 2nd · Edit".
  - Rows whose `subject_id` is not in `subjects` are skipped.
  - Rows are ordered by the `subjects` list order, not by the API order (UUID).
- Opened: the heading "Grade level by subject", then one row per entry: a Subject select, a Grade Level select, and a "Remove" button. Then "+ Add subject".
  - Each row's Subject options leave out Subjects used by other rows.
  - The Grade Level options leave out `homeGradeLevelId` when it is set.
  - "+ Add subject" is disabled when every Subject has a row. It adds the first unused Subject with the first non-home Grade Level.
- It always starts collapsed. With rows it shows the summary, and "Edit" opens it.

`StudentDialog` changes:
- It holds `subjectGradeLevels` state, initialized from `student?.subject_grade_levels ?? []` on open.
- **When the home Grade Level select changes,** it immediately removes rows equal to the new home level, so the change is visible before Save.
- On submit it sends `subject_grade_levels: subjectGradeLevels.filter(r => r.grade_level_id !== gradeLevelId)` on both create and update. This is a safety net. The home level is always set, because `RosterSection.tsx:49` defaults it to `gradeLevels[0]`.

Roster list: under a Student with rows, a muted line "Reading: 2nd, Writing: 2nd". It uses the same ", " format as the dialog summary, without " · Edit". Export `describeSubjectGradeLevels(rows, subjects, gradeLevels): string`, which returns "Reading: 2nd, Writing: 2nd", from the field file, and use it in both places.

- [ ] **Step 1: Write failing tests** in `SubjectGradeLevelsField.test.tsx`, using the `ScoreEntryList.test.tsx` pattern with no QueryClient:
  - Hidden with one Grade Level, and hidden with no Subjects.
  - Collapsed by default. Clicking the link shows "Grade level by subject".
  - "+ Add subject" calls `onChange` with one row. The new row's Grade Level is not the home level.
  - The Subject select in row 2 does not offer row 1's Subject.
  - "Remove" calls `onChange` without that row.
  - The collapsed summary shows "Reading: 2nd, Writing: 2nd" in `subjects` order, and skips an unknown `subject_id`.
- [ ] **Step 2:** Run `npm test -- SubjectGradeLevelsField`. Expect FAIL.
- [ ] **Step 3:** Implement `SubjectGradeLevelsField` and `describeSubjectGradeLevels`.
- [ ] **Step 4:** Wire the field into `StudentDialog` and the roster rows. Add one `RosterSection`-level test if a QueryClient wrapper is cheap: changing the home Grade Level removes a row equal to it. Otherwise rely on the browser check in Task 7.
- [ ] **Step 5:** Run the frontend gate. Expect PASS.
- [ ] **Step 6:** Commit: "Set Subject Grade Levels when adding or editing a Student (#46)".

### Task 6: Domain docs

**Files:**
- Modify: `CONTEXT.md` (Grade Level changed, Subject Grade Level added, Audience clarified, with the wording verbatim from the spec's "Domain language")
- Create: `docs/adr/0005-subject-grade-levels.md` (status: accepted, in the style of ADR-0004). Considered options A, B and C as in the spec's Approaches table. Consequences: Scores are kept when the level changes, and composite FKs are deferred to #34.
- Modify: `docs/adr/0002-grade-computation-policy.md`: add an "Amended by ADR-0005" note where the Audience is mentioned.

- [ ] **Step 1:** Write the three edits.
- [ ] **Step 2:** Commit: "Document Subject Grade Levels: CONTEXT.md, ADR-0005 (#46)".

### Task 7: Verify end to end

- [ ] **Step 1:** Run both gates in full, plus the contract diff. The `alembic` round trip must pass.
- [ ] **Step 2: Browser check** against a throwaway DB `gradebook_e2e` (dev servers, seeded with a dev token, as for #27 and #44). Seed a class with two Grade Levels, Reading and Writing, a 2nd-only Reading Assignment and a 2nd-only Writing Assignment, and Student Sam (1st).
  - Edit Sam: the link is there and collapsed. Add Reading→2nd and Save. The roster shows "Reading: 2nd".
  - Enter scores → Reading → the 2nd-only Assignment lists Sam with tag "2nd". Writing's 2nd-only Assignment does not list Sam.
  - Score Sam in Reading. Grades → Reading counts it, and the tag shows "2nd".
  - Add a new student "Ann" with Writing→2nd in the add dialog. The roster shows "Writing: 2nd".
  - Edit Sam, change Reading→2nd to Reading→3rd if a third level is seeded, and Save. It sticks.
  - Change Sam's home level to 2nd. The Reading row disappears in the dialog right away.
  - Delete the class. It succeeds.
  - Clean up: stop the servers, drop the DB, delete the token.
- [ ] **Step 3:** Open the PR "Subject Grade Levels for in-between Students (#46)" against `main`, with "Closes #46. Part of #21." This migration only adds a table, so there is no special rollout. It deploys on merge.
