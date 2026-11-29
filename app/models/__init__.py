# Import user models.
from app.models.users import User, Role


# Import academic models.
from app.models.academics import (
    Department,
    Batch,
    Section,
    MentorGroup,
    Student,
    StudentStatus,
    Subject,
    TeachingAssignment,
    RollCounter,
)


# Import registration models.
from app.models.registration import (
    Registration,
    RegistrationStatus,
)


# Import Day 2 and Day 3 models.
from app.models.later import (
    Attendance,
    AttendanceStatus,
    Mark,
    ExamType,
    Exam,
    ExamSchedule,
    HallTicket,
    LeaveRequest,
    LeaveStatus,
    Notice,
    NoticeAudience,
)