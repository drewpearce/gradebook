import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.schemas.types import NoNulStr

# Annotated metadata applies in order, so the constraints (which strip first, then
# check length) must come before NoNulStr's AfterValidator.
FirstName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120), NoNulStr
]
LastName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120), NoNulStr]


class SubjectGradeLevel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subject_id: uuid.UUID
    grade_level_id: uuid.UUID


class StudentCreate(BaseModel):
    first_name: FirstName
    last_name: LastName = ""
    grade_level_id: uuid.UUID
    subject_grade_levels: list[SubjectGradeLevel] = []


class StudentUpdate(BaseModel):
    first_name: FirstName | None = None
    last_name: LastName | None = None
    grade_level_id: uuid.UUID | None = None
    # Absent = unchanged; a list replaces the whole set (explicit null is a 422).
    subject_grade_levels: list[SubjectGradeLevel] | None = None


class StudentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    class_id: uuid.UUID
    grade_level_id: uuid.UUID
    first_name: str
    last_name: str
    subject_grade_levels: list[SubjectGradeLevel]
    created_at: datetime
    updated_at: datetime
