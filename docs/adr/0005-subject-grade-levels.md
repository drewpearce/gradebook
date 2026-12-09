---
status: accepted
---

# Students can work at a different Grade Level per Subject

Katie's combination class has a few Students who do another Grade Level's work in one
Subject for the whole semester. For example, a 1st grader does 2nd-grade Reading but
1st-grade Writing. A Student has one Grade Level, so the app could not record this work.

A Student can now have an optional **Subject Grade Level** for any Subject in their Class.
It replaces the Student's Grade Level for that Subject only. Every Audience check uses the
effective Grade Level: the Subject Grade Level if set, else the Grade Level. This amends the
Audience wording in [ADR-0002](0002-grade-computation-policy.md). The grade policy itself
does not change.

## Considered options

- **A. Optional Subject Grade Level per Student and Subject (chosen).** One small table and
  one lookup per Audience check. No change for typical Students. It records exactly what
  Katie decides.
- **B. A Student belongs to several Grade Levels.** Rejected: an in-between Student sees both
  Grade Levels' Assignments in every Subject all semester. The app cannot tell skipped work
  from work that is not theirs.
- **C. Every Student has a Grade Level per Subject, with no home level.** Rejected: setup
  becomes a grid for every Student. It adds entry for everyone to serve a few.

## Consequences

- A new table `student_subject_grade_levels` has the primary key (`student_id`, `subject_id`).
- Deleting a Subject or a Student cascades to its Subject Grade Levels.
- A Grade Level that a Subject Grade Level uses cannot be deleted. The API returns 409.
- The `grade_level_id` foreign key is `DEFERRABLE INITIALLY DEFERRED`. This lets a whole-Class
  delete still work.
- A Subject Grade Level equal to the Student's Grade Level is never stored.
- Scores are kept when a Subject Grade Level changes. They stop counting while outside the
  Audience and count again if the level changes back.
- The API checks that the Subject and Grade Level belong to the Student's Class. Composite
  foreign keys for this are left to #34.
