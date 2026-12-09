# Design: per-Subject Grade Levels for in-between Students (#46)

Status: approved (Drew, 2026-12-09) · Issue: #46 (from Katie's feedback, #26) · Map: #21

## Intent

Katie's humanities class combines two Grade Levels. A few Students sit between them. For a
given Subject they do the other Grade Level's work for the whole semester. For example, a 1st
grader does 2nd-grade Reading but 1st-grade Writing.

Today each Student has exactly one Grade Level, and an Assignment applies to a Student only
when its Audience includes that Grade Level (`CONTEXT.md`, ADR-0002). The API refuses a Score
outside the Audience (`backend/app/api/routers/scores.py:50`). So Katie cannot record the 2nd-grade
Reading work of a 1st-grade Student at all.

The outcome: Katie marks, once per semester, which Subjects an in-between Student does at a
different Grade Level. Score entry, Score validation and the Grade for that Subject then follow
that level.

## Goals

- A Student can have a **Subject Grade Level** for any Subject in their Class. The Subject
  Grade Level replaces the Student's Grade Level for that Subject only.
- It is **optional**. With no Subject Grade Level, a Subject uses the Student's Grade Level
  (the "home" Grade Level), exactly as today.
- Everything that uses the Audience rule uses the **effective Grade Level** for the
  Assignment's Subject:
  - which Students the score-entry page lists for an Assignment
  - whether the API accepts a Score
  - which Assignments count in the Subject's Grade
- Katie can see who has a Subject Grade Level without opening a dialog.

## Non-goals

- Per-Assignment exceptions. Katie decides per Subject for the semester, not per Assignment.
- Changing Assignments or their Audience. Both stay as they are.
- History of changes. A Subject Grade Level is current state, not a timeline.
- Semesters or terms as a concept.

## Anti-goals (a failure even if it works)

- Extra setup for typical Students. Nearly every Student has no Subject Grade Level, and the
  edit dialog must look as it does today for them.
- A grid of Grade Levels per Subject for every Student (rejected approach C).
- Silent data loss. Changing a Subject Grade Level must never delete Scores.

## Domain language (updates `CONTEXT.md`)

- **Grade Level** (changed): "The year cohort a Student belongs to. A Student has one Grade
  Level, and it applies to every Subject unless a Subject Grade Level replaces it for one
  Subject."
- **Subject Grade Level** (new): "The Grade Level a Student works at in one Subject, when it
  differs from their Grade Level. Optional. Set for the semester. Determines which Assignments
  in that Subject apply to the Student."
  _Avoid_: override, exception, placement.
- **Audience** (clarified): "A Student's Grade counts the Assignments whose Audience includes
  the Student's Grade Level **for that Subject** (their Subject Grade Level if set, else their
  Grade Level)."

Record the decision in a new **ADR-0005** ("Students can work at a different Grade Level per
Subject"). It amends the Audience wording in ADR-0002, but not the grade policy.

## Approaches

| | Approach | Trade-off | Decision |
|---|---|---|---|
| **A** | Optional Subject Grade Level per Student and Subject. The home Grade Level is unchanged. | One small table and one lookup per Audience check. No change for typical Students. Records exactly what Katie decides. | **Chosen** (Drew, 2026-12-09) |
| B | A Student can belong to several Grade Levels and sees all their Assignments. | Cheap, but an in-between Student sees both Grade Levels' Assignments in every Subject all semester. The app cannot tell skipped work from work that is not theirs. | Rejected |
| C | Every Student has a Grade Level per Subject, with no home level. | Most general, but setup becomes a grid for every Student. Extra entry for everyone, to serve a few. | Rejected |

## Design

### Data

New table `student_subject_grade_levels`:

| Column | Notes |
|---|---|
| `student_id` | FK → students, `ON DELETE CASCADE` |
| `subject_id` | FK → subjects, `ON DELETE CASCADE` |
| `grade_level_id` | FK → grade_levels |
| PK `(student_id, subject_id)` | At most one Subject Grade Level per Student and Subject. |

- The API checks that the Subject and the Grade Level belong to the Student's Class, and
  returns 422 otherwise. Composite FKs for this are left to #34, which covers the same
  cross-Class integrity for Scores and Audience.
- A row whose Grade Level equals the Student's Grade Level means nothing. The API does not store
  one: it drops such rows on write (see "Changing the Grade Level").
- A migration creates the table. No data migration: every Student starts with no Subject Grade
  Level, which is today's behavior.

### API

- `StudentRead` gains `subject_grade_levels: [{subject_id, grade_level_id}]`, sorted by
  `subject_id` for a stable order. It is empty for nearly every Student.
- `StudentUpdate` gains optional `subject_grade_levels`. When present, it **replaces** the whole
  list. The edit dialog always sends the full list. Absent means unchanged.
- `StudentCreate` gains the same optional field (default empty).
- Validation, each a 422:
  - a Subject or Grade Level from another Class
  - the same Subject twice
- **Changing the Grade Level:** when a PATCH changes `grade_level_id`, the API drops any Subject
  Grade Level that now equals the new Grade Level. The others are kept.
- **Deleting a Grade Level** stays blocked (409) while anything references it. Subject Grade
  Levels count as references, alongside Students and Audience.
- **Deleting a Subject** cascades its Subject Grade Levels.

### One rule, everywhere: the effective Grade Level

Add one function, and route every Audience check through it:

- Backend: `effective_grade_level(student, subject_id) -> UUID` beside `applies_to` in
  `backend/app/domain/audience.py`. Keep it pure: it takes the Student's Grade Level id and a
  `{subject_id: grade_level_id}` map.
- Frontend: `assignmentAppliesToStudent(student, assignment)` in `frontend/src/lib/audience.ts`
  uses `student.subject_grade_levels` and `assignment.subject_id`. Its signature does not
  change, so its call sites in `ScoreEntryList.tsx` and `SubjectGrades.tsx` need no edit.

The call sites that change are the ones that today pass `student.grade_level_id`:

- `backend/app/api/routers/scores.py:50`: the Score validation
- `backend/app/services/grades.py:163` and `:178`: single and roster Grades

`backend/app/domain/grades.py` already takes `student_grade_level_id` as an input, so the grade
policy itself does not change.

### Scores when a Subject Grade Level changes

Scores are never deleted. If Katie changes a Student's Reading level from 1st to 2nd, the
Scores on 1st-grade-only Reading Assignments stay stored. They stop counting, because an
Assignment outside the Audience is not counted (ADR-0002), and they are hidden from score
entry. Changing the level back makes them count again.

### UI

**Edit student dialog** (`frontend/src/components/setup/RosterSection.tsx`):

- The dialog is unchanged except for one line at the bottom.
- With no Subject Grade Levels, that line is a link: "Different grade level for a subject?"
  It is **collapsed by default**.
- With Subject Grade Levels, the collapsed line is a summary: "Reading: 2nd, Writing: 2nd ·
  Edit".
- Opening it shows one row per Subject Grade Level: `[Subject ▾] [Grade level ▾] Remove`, then
  "+ Add subject".
  - The Subject list leaves out Subjects that already have a row.
  - The Grade Level list leaves out the Student's (home) Grade Level.
  - Remove deletes the row, and the Subject goes back to the Grade Level.
  - "+ Add subject" is disabled when every Subject has a row.
- The link does not appear when the Class has fewer than 2 Grade Levels, or no Subjects. This is
  the same progressive disclosure as Audience.
- **The add-Student dialog shows the same collapsed link** (Drew, 2026-12-09), under the same
  conditions. Add and Edit already share one component (`StudentDialog` in `RosterSection.tsx`),
  so the section is written once. `StudentCreate` already takes `subject_grade_levels`. With no
  Subjects yet, the link does not appear, and Katie sets it later through Edit.
- In the add dialog the home Grade Level may still be unset. While it is unset, the section's
  Grade Level list shows every Grade Level. On save, rows equal to the chosen home Grade Level
  are dropped (same rule as below).

**Roster list:** under the name of a Student with Subject Grade Levels, a muted line:
"Reading: 2nd · Writing: 2nd".

**Enter scores and Grades:** the Grade Level tag next to a Student's name shows the **effective**
Grade Level for the current Subject. For example, "2nd" in Reading for a 1st grader with a
Reading Subject Grade Level.

### Mockup

```
Edit student
  First name   [ Sam        ]
  Last name    [ Ortiz      ]
  Grade level  [ 1st      ▾ ]

  Different grade level for a subject?          ← collapsed by default
                                    [Cancel] [Save]

(opened)
  Grade level by subject
    [ Reading ▾ ]  [ 2nd ▾ ]   Remove
    + Add subject
```

## Constraints

- Production has real data: 7 Students, 10 Subjects, 206 Assignments, 1,173 Scores. The
  migration only adds a table, so no existing row changes.
- Merging deploys automatically (`deploy.yml`), and the release step runs the migration.
- CI gates:
  - `alembic check` and the downgrade/upgrade round trip
  - the OpenAPI contract and the generated client (`frontend/openapi.json`,
    `src/api/schema.d.ts`)
  - pyright strict, ruff, pytest
  - oxlint, prettier, vitest, build
- Domain vocabulary per `CONTEXT.md`: Student, Subject, Grade Level, Audience, Score, Grade.

## Tests that must exist

- **Domain:** `effective_grade_level` returns the Subject Grade Level when set, else the Grade
  Level.
- **API:**
  - With a Reading Subject Grade Level of 2nd, a 1st-grade Student can be scored on a 2nd-only
    Reading Assignment.
  - That Student cannot be scored on a 2nd-only Writing Assignment (422).
  - That Student cannot be scored on a 1st-only Reading Assignment (422).
- **Grades:**
  - That Student's Reading Grade counts the 2nd-grade Assignments, not the 1st-grade ones.
  - Writing is unchanged.
  - The roster Grades agree.
- **Validation:**
  - a Subject from another Class → 422
  - a duplicate Subject → 422
  - a PATCH that replaces the list
  - a PATCH that changes the Grade Level drops the rows that now equal it
  - deleting a referenced Grade Level → 409
  - deleting a Subject cascades
- **Scores kept:** switching the Subject Grade Level and back restores the same Grade.
- **Frontend:**
  - `assignmentAppliesToStudent` with and without a Subject Grade Level
  - the edit dialog: collapsed by default, adds and removes rows, sends the full list
- the add dialog: same section, and a new Student created with a Subject Grade Level
  - the hidden link with one Grade Level

## Calls made during review (Claude's, not Drew's — check these)

- A submitted Subject Grade Level equal to the Student's Grade Level is **dropped silently**, not
  rejected with 422. This is the same rule as on a Grade Level change.
- If Katie changes the home Grade Level in the same edit, the dialog filters out any row that now
  equals it before saving. The API also drops such rows.
- The new relationships use `passive_deletes=True`, so the DB `ON DELETE CASCADE` handles
  Student and Subject deletes. This matches the existing models.
- Dropping a row equal to the home Grade Level on a Grade Level change (see API).

## Left to the builder

- Component structure of the Subject Grade Level section inside `StudentDialog`.
- Exact query shape for loading Subject Grade Levels: a relationship on `Student` with
  `selectinload`, or a separate query per roster. It must not be one query per Student.
- Copy details beyond the strings above.
- Migration revision id.
