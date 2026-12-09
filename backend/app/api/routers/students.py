from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import SessionDep, apply_patch, commit_or_conflict, get_or_404
from app.models import Class, GradeLevel, Student, StudentSubjectGradeLevel, Subject
from app.schemas.roster import StudentCreate, StudentRead, StudentUpdate, SubjectGradeLevel

router = APIRouter(tags=["students"])


def _validate_grade_level(session: Session, class_id: UUID, grade_level_id: UUID) -> None:
    """A Student's Grade Level must belong to the Student's Class."""
    grade_level = session.get(GradeLevel, grade_level_id)
    if grade_level is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Grade level not found")
    if grade_level.class_id != class_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Grade level must belong to the student's class.",
        )


def _422(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)


def _set_subject_grade_levels(
    session: Session, student: Student, rows: list[SubjectGradeLevel]
) -> None:
    """Replace the Student's Subject Grade Levels with ``rows``.

    Rows equal to the home Grade Level are dropped. The stored set is diffed by
    subject in place: student_id is never set by hand (it is None before the first
    flush on create) and the composite PK is never swapped via delete+insert.
    """
    subject_ids = [r.subject_id for r in rows]
    if len(set(subject_ids)) != len(subject_ids):
        raise _422("Each subject may appear only once.")
    if rows:
        found_subjects = {
            s.id: s for s in session.scalars(select(Subject).where(Subject.id.in_(subject_ids)))
        }
        level_ids = {r.grade_level_id for r in rows}
        found_levels = {
            g.id: g for g in session.scalars(select(GradeLevel).where(GradeLevel.id.in_(level_ids)))
        }
        missing = (set(subject_ids) - found_subjects.keys()) | (level_ids - found_levels.keys())
        if missing:
            raise _422(f"Subject(s) or grade level(s) not found: {sorted(map(str, missing))}")
        if any(s.class_id != student.class_id for s in found_subjects.values()) or any(
            g.class_id != student.class_id for g in found_levels.values()
        ):
            raise _422("Subjects and grade levels must belong to the student's class.")

    wanted = {
        r.subject_id: r.grade_level_id for r in rows if r.grade_level_id != student.grade_level_id
    }
    existing = {r.subject_id: r for r in student.subject_grade_levels}
    for subject_id, row in existing.items():
        if subject_id in wanted:
            row.grade_level_id = wanted[subject_id]
        else:
            student.subject_grade_levels.remove(row)
    for subject_id, grade_level_id in wanted.items():
        if subject_id not in existing:
            student.subject_grade_levels.append(
                StudentSubjectGradeLevel(subject_id=subject_id, grade_level_id=grade_level_id)
            )


@router.post(
    "/classes/{class_id}/students",
    response_model=StudentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_student(class_id: UUID, payload: StudentCreate, session: SessionDep) -> Student:
    get_or_404(session, Class, class_id, "Class")
    _validate_grade_level(session, class_id, payload.grade_level_id)
    student = Student(
        class_id=class_id,
        grade_level_id=payload.grade_level_id,
        first_name=payload.first_name,
        last_name=payload.last_name,
    )
    _set_subject_grade_levels(session, student, payload.subject_grade_levels)
    session.add(student)
    commit_or_conflict(session)
    session.refresh(student)
    return student


@router.get("/classes/{class_id}/students", response_model=list[StudentRead])
def list_students(class_id: UUID, session: SessionDep) -> list[Student]:
    get_or_404(session, Class, class_id, "Class")
    return list(
        session.scalars(
            select(Student)
            .where(Student.class_id == class_id)
            .order_by(func.lower(Student.last_name), func.lower(Student.first_name), Student.id)
        )
    )


@router.get("/students/{student_id}", response_model=StudentRead)
def get_student(student_id: UUID, session: SessionDep) -> Student:
    return get_or_404(session, Student, student_id, "Student")


@router.patch("/students/{student_id}", response_model=StudentRead)
def update_student(student_id: UUID, payload: StudentUpdate, session: SessionDep) -> Student:
    student = get_or_404(session, Student, student_id, "Student")
    data = payload.model_dump(exclude_unset=True)
    # An explicit null is a 422 here (unlike the Audience PATCH, where null means []).
    if "subject_grade_levels" in data and payload.subject_grade_levels is None:
        raise _422("subject_grade_levels cannot be null")
    data.pop("subject_grade_levels", None)  # not a column; apply_patch would KeyError
    if data.get("grade_level_id") is not None:
        _validate_grade_level(session, student.class_id, data["grade_level_id"])
    apply_patch(student, data)
    if "subject_grade_levels" in payload.model_fields_set or "grade_level_id" in data:
        # Home level applied first, so rows equal to the new home level are dropped.
        rows = payload.subject_grade_levels
        if rows is None:
            rows = [SubjectGradeLevel.model_validate(r) for r in student.subject_grade_levels]
        _set_subject_grade_levels(session, student, rows)
    commit_or_conflict(session)
    session.refresh(student)
    return student


@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(student_id: UUID, session: SessionDep) -> None:
    session.delete(get_or_404(session, Student, student_id, "Student"))
    session.commit()
