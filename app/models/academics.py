from datetime import datetime, date, timezone
from enum import Enum
from typing import Optional

from sqlmodel import SQLModel, Field, Relationship

from app.models.users import User


# Student academic status.
class StudentStatus(str, Enum):
    active = "active"
    detained = "detained"
    graduated = "graduated"
    dropped = "dropped"


# 1. Department table.
class Department(SQLModel, table=True):

    __tablename__ = "departments"

    id: Optional[int] = Field(default=None, primary_key=True)

    code: str = Field(unique=True, index=True)

    name: str

    intake: int = Field(default=120)

    hod_user_id: Optional[int] = Field(
        default=None,
        foreign_key="users.id"
    )


# 2. Batch table.
class Batch(SQLModel, table=True):

    __tablename__ = "batches"

    id: Optional[int] = Field(default=None, primary_key=True)

    department_id: int = Field(
        foreign_key="departments.id",
        index=True
    )

    start_year: int

    end_year: int


# 3. Section table.
class Section(SQLModel, table=True):

    __tablename__ = "sections"

    id: Optional[int] = Field(default=None, primary_key=True)

    batch_id: int = Field(
        foreign_key="batches.id",
        index=True
    )

    name: str

    current_year: int = Field(ge=1, le=4)

    current_semester: int = Field(ge=1, le=8)

    capacity: int = Field(default=60)


# 4. Mentor Group table.
class MentorGroup(SQLModel, table=True):

    __tablename__ = "mentor_groups"

    id: Optional[int] = Field(default=None, primary_key=True)

    section_id: int = Field(
        foreign_key="sections.id",
        index=True
    )

    name: str

    mentor_user_id: int = Field(
        foreign_key="users.id"
    )

    capacity: int = Field(default=30)


# 5. Student table.
class Student(SQLModel, table=True):

    __tablename__ = "students"

    id: Optional[int] = Field(default=None, primary_key=True)

    user_id: int = Field(
        foreign_key="users.id",
        unique=True
    )

    roll_number: str = Field(
        unique=True,
        index=True
    )

    full_name: str

    dob: date

    gender: str

    phone: str

    email: str

    parent_name: str

    department_id: int = Field(
        foreign_key="departments.id",
        index=True
    )

    batch_id: int = Field(
        foreign_key="batches.id"
    )

    section_id: int = Field(
        foreign_key="sections.id",
        index=True
    )

    mentor_group_id: Optional[int] = Field(
        default=None,
        foreign_key="mentor_groups.id"
    )

    quota: str

    admission_year: int

    status: StudentStatus = Field(
        default=StudentStatus.active,
        index=True
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    # Relationships for easier template access.
    user: User = Relationship()

    department: Department = Relationship()

    section: Section = Relationship()

    mentor_group: Optional[MentorGroup] = Relationship()


# 6. Subject table.
class Subject(SQLModel, table=True):

    __tablename__ = "subjects"

    id: Optional[int] = Field(default=None, primary_key=True)

    code: str = Field(index=True)

    name: str

    department_id: int = Field(
        foreign_key="departments.id",
        index=True
    )

    year: int

    semester: int

    credits: int


# 7. Teaching Assignment table.
class TeachingAssignment(SQLModel, table=True):

    __tablename__ = "teaching_assignments"

    id: Optional[int] = Field(default=None, primary_key=True)

    subject_id: int = Field(
        foreign_key="subjects.id",
        index=True
    )

    section_id: int = Field(
        foreign_key="sections.id",
        index=True
    )

    teacher_user_id: int = Field(
        foreign_key="users.id",
        index=True
    )


# 8. Roll Counter table.
class RollCounter(SQLModel, table=True):

    __tablename__ = "roll_counters"

    __table_args__ = (
        __import__("sqlalchemy").UniqueConstraint(
            "department_id",
            "admission_year",
            name="uq_roll_counter_department_year"
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)

    department_id: int = Field(
        foreign_key="departments.id"
    )

    admission_year: int

    last_serial: int = Field(default=0)