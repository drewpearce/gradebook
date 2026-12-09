"""The Audience rule, pure (no ORM): which Grade Levels an Assignment applies to."""

from collections.abc import Collection, Mapping
from uuid import UUID


def applies_to(audience_grade_level_ids: Collection[UUID], grade_level_id: UUID) -> bool:
    """Whether an Assignment with this Audience applies to a Grade Level.

    An empty Audience applies to every Grade Level — matching progressive
    disclosure, where a Class with a single Grade Level never sets an Audience.
    Otherwise the Assignment applies only to the listed Grade Levels. Per ADR-0002,
    an Assignment outside a Student's Audience is not counted for them — it is not
    a zero.
    """
    return not audience_grade_level_ids or grade_level_id in audience_grade_level_ids


def effective_grade_level(
    grade_level_id: UUID, subject_grade_levels: Mapping[UUID, UUID], subject_id: UUID
) -> UUID:
    """The Grade Level a Student works at in one Subject.

    A Subject Grade Level is the Grade Level a Student works at in one Subject when
    it differs from their Grade Level. It is optional and set for the semester (see
    the spec in docs/superpowers/specs/2026-12-09-subject-grade-levels-design.md).
    Without one, the Subject uses the Student's Grade Level.
    """
    return subject_grade_levels.get(subject_id, grade_level_id)
