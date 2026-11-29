from datetime import datetime, date, timezone
from enum import Enum
from typing import Optional

from sqlmodel import SQLModel, Field

from app.models.users import Role


# Attendance status.
class AttendanceStatus(str, Enum):
    present = "present"
    absent = "absent"
    late = "late"


# Examination type.
class ExamType(str, Enum):
    mid1 = "mid1"
    mid2 = "mid2"
    internal = "internal"
    semester = "semester"


# Leave request status.
class LeaveStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


# Notice audience.
class NoticeAudience(str, Enum):
    all = "all"
    department = "department"
    section = "section"
    role = "role"


# 1. Attendance table.
class Attendance(SQLModel, table=True):

    __tablename__ = "attendance"

    __table_args__ = (
        __import__("sqlalchemy").UniqueConstraint(
            "student_id",
            "date",
            "period",
            name="uq_attendance_student_date_period"
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)

    student_id: int = Field(
        foreign_key="students.id",
        index=True
    )

    section_id: int = Field(
        foreign_key="sections.id",
        index=True
    )

    date: date

    period: int = Field(ge=1, le=7)

    status: AttendanceStatus

    marked_by_user_id: int = Field(
        foreign_key="users.id"
    )


# 2. Mark table.
class Mark(SQLModel, table=True):

    __tablename__ = "marks"

    id: Optional[int] = Field(default=None, primary_key=True)

    student_id: int = Field(
        foreign_key="students.id",
        index=True
    )

    subject_id: int = Field(
        foreign_key="subjects.id",
        index=True
    )

    exam_type: ExamType

    max_marks: float

    marks_obtained: float

    entered_by_user_id: int = Field(
        foreign_key="users.id"
    )


# 3. Exam table.
class Exam(SQLModel, table=True):

    __tablename__ = "exams"

    id: Optional[int] = Field(default=None, primary_key=True)

    name: str

    department_id: int = Field(
        foreign_key="departments.id",
        index=True
    )

    year: int

    semester: int

    start_date: date

    end_date: date

    is_published: bool = Field(default=False)


# 4. Exam Schedule table.
class ExamSchedule(SQLModel, table=True):

    __tablename__ = "exam_schedules"

    id: Optional[int] = Field(default=None, primary_key=True)

    exam_id: int = Field(
        foreign_key="exams.id",
        index=True
    )

    subject_id: int = Field(
        foreign_key="subjects.id"
    )

    exam_date: date

    session: str  # FN or AN

    room: str


# 5. Hall Ticket table.
class HallTicket(SQLModel, table=True):

    __tablename__ = "hall_tickets"

    id: Optional[int] = Field(default=None, primary_key=True)

    exam_id: int = Field(
        foreign_key="exams.id",
        index=True
    )

    student_id: int = Field(
        foreign_key="students.id",
        index=True
    )

    ticket_no: str = Field(unique=True, index=True)

    is_eligible: bool

    reason: Optional[str] = Field(default=None)

    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


# 6. Leave Request table.
class LeaveRequest(SQLModel, table=True):

    __tablename__ = "leave_requests"

    id: Optional[int] = Field(default=None, primary_key=True)

    student_id: int = Field(
        foreign_key="students.id",
        index=True
    )

    from_date: date

    to_date: date

    reason: str

    status: LeaveStatus = Field(
        default=LeaveStatus.pending,
        index=True
    )

    decided_by_user_id: Optional[int] = Field(
        default=None,
        foreign_key="users.id"
    )


# 7. Notice table.
class Notice(SQLModel, table=True):

    __tablename__ = "notices"

    id: Optional[int] = Field(default=None, primary_key=True)

    title: str

    body: str

    audience: NoticeAudience

    department_id: Optional[int] = Field(
        default=None,
        foreign_key="departments.id"
    )

    section_id: Optional[int] = Field(
        default=None,
        foreign_key="sections.id"
    )

    role: Optional[Role] = Field(default=None)

    created_by_user_id: int = Field(
        foreign_key="users.id"
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )