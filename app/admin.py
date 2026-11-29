"""SQLAdmin configuration for Management.

This module wires SQLAdmin into the FastAPI app and restricts access to users
with the Management role. It intentionally exposes no password hashes.
"""

from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from sqlmodel import Session, select

from app.config import settings
from app.database import engine
from app.models.academics import (
    Batch,
    Department,
    MentorGroup,
    Section,
    Student,
    Subject,
    TeachingAssignment,
)
from app.models.later import (
    Attendance,
    Exam,
    ExamSchedule,
    HallTicket,
    LeaveRequest,
    Mark,
    Notice,
)
from app.models.registration import Registration
from app.models.users import Role, User
from app.security import verify_password


class AdminAuth(AuthenticationBackend):
    """Authenticate only active Management users for /admin."""

    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))

        with Session(engine) as session:
            user = session.exec(
                select(User).where(User.username == username)
            ).first()

            if not user or not user.is_active:
                return False

            role = user.role.value if hasattr(user.role, "value") else user.role
            if role != Role.management.value:
                return False

            if not verify_password(password, user.password_hash):
                return False

            request.session.update(
                {
                    "admin_user_id": str(user.id),
                    "admin_role": role,
                }
            )
            return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        user_id = request.session.get("admin_user_id")
        role = request.session.get("admin_role")

        if not user_id or role != Role.management.value:
            return False

        try:
            user_id_int = int(user_id)
        except (TypeError, ValueError):
            return False

        with Session(engine) as session:
            user = session.get(User, user_id_int)
            if not user or not user.is_active:
                return False

            current_role = (
                user.role.value if hasattr(user.role, "value") else user.role
            )
            return current_role == Role.management.value


# -----------------------------
# People
# -----------------------------


class UserAdmin(ModelView, model=User):
    name = "User"
    name_plural = "Users"
    category = "People"
    icon = "fa-solid fa-user"

    column_list = [
        User.id,
        User.username,
        User.full_name,
        User.email,
        User.role,
        User.department_id,
        User.is_active,
        User.must_change_password,
        User.created_at,
    ]
    column_details_exclude_list = [User.password_hash]
    form_excluded_columns = [User.password_hash]
    column_searchable_list = [User.username, User.role]
    column_sortable_list = [User.id, User.username, User.full_name, User.role]


class StudentAdmin(ModelView, model=Student):
    name = "Student"
    name_plural = "Students"
    category = "People"
    icon = "fa-solid fa-graduation-cap"

    column_list = [
        Student.id,
        Student.roll_number,
        Student.full_name,
        Student.department_id,
        Student.section_id,
        Student.status,
    ]
    column_searchable_list = [Student.roll_number, Student.full_name]
    column_sortable_list = [
        Student.id,
        Student.roll_number,
        Student.full_name,
        Student.status,
    ]


# -----------------------------
# Academics
# -----------------------------


class DepartmentAdmin(ModelView, model=Department):
    name = "Department"
    name_plural = "Departments"
    category = "Academics"
    column_list = [Department.id, Department.code, Department.name, Department.intake, Department.hod_user_id]
    column_searchable_list = [Department.code, Department.name]


class BatchAdmin(ModelView, model=Batch):
    name = "Batch"
    name_plural = "Batches"
    category = "Academics"
    column_list = [Batch.id, Batch.department_id, Batch.start_year, Batch.end_year]
    column_searchable_list = [Batch.start_year, Batch.end_year]


class SectionAdmin(ModelView, model=Section):
    name = "Section"
    name_plural = "Sections"
    category = "Academics"
    column_list = [Section.id, Section.batch_id, Section.name, Section.current_year, Section.current_semester, Section.capacity]
    column_searchable_list = [Section.name]


class MentorGroupAdmin(ModelView, model=MentorGroup):
    name = "Mentor group"
    name_plural = "Mentor groups"
    category = "Academics"
    column_list = [MentorGroup.id, MentorGroup.section_id, MentorGroup.name, MentorGroup.mentor_user_id, MentorGroup.capacity]
    column_searchable_list = [MentorGroup.name]


class SubjectAdmin(ModelView, model=Subject):
    name = "Subject"
    name_plural = "Subjects"
    category = "Academics"
    column_list = [Subject.id, Subject.code, Subject.name, Subject.department_id, Subject.year, Subject.semester, Subject.credits]
    column_searchable_list = [Subject.code, Subject.name]


class TeachingAssignmentAdmin(ModelView, model=TeachingAssignment):
    name = "Teaching assignment"
    name_plural = "Teaching assignments"
    category = "Academics"
    column_list = [TeachingAssignment.id, TeachingAssignment.subject_id, TeachingAssignment.section_id, TeachingAssignment.teacher_user_id]


# -----------------------------
# Admissions
# -----------------------------


class RegistrationAdmin(ModelView, model=Registration):
    name = "Registration"
    name_plural = "Registrations"
    category = "Admissions"
    column_list = [
        Registration.id,
        Registration.reference_no,
        Registration.full_name,
        Registration.department_id,
        Registration.status,
        Registration.submitted_at,
        Registration.decided_at,
    ]
    column_searchable_list = [Registration.reference_no, Registration.status]
    column_sortable_list = [Registration.id, Registration.reference_no, Registration.status, Registration.submitted_at]


# -----------------------------
# Exams and attendance
# -----------------------------


class AttendanceAdmin(ModelView, model=Attendance):
    name = "Attendance"
    name_plural = "Attendance"
    category = "Exams and attendance"
    column_list = [Attendance.id, Attendance.student_id, Attendance.section_id, Attendance.date, Attendance.period, Attendance.status, Attendance.marked_by_user_id]
    column_searchable_list = [Attendance.status]


class MarkAdmin(ModelView, model=Mark):
    name = "Mark"
    name_plural = "Marks"
    category = "Exams and attendance"
    column_list = [Mark.id, Mark.student_id, Mark.subject_id, Mark.exam_type, Mark.marks_obtained, Mark.max_marks, Mark.entered_by_user_id]
    column_searchable_list = [Mark.exam_type]


class ExamAdmin(ModelView, model=Exam):
    name = "Exam"
    name_plural = "Exams"
    category = "Exams and attendance"
    column_list = [Exam.id, Exam.name, Exam.department_id, Exam.year, Exam.semester, Exam.start_date, Exam.end_date, Exam.is_published]
    column_searchable_list = [Exam.name]


class ExamScheduleAdmin(ModelView, model=ExamSchedule):
    name = "Exam schedule"
    name_plural = "Exam schedules"
    category = "Exams and attendance"
    column_list = [ExamSchedule.id, ExamSchedule.exam_id, ExamSchedule.subject_id, ExamSchedule.exam_date, ExamSchedule.session, ExamSchedule.room]


class HallTicketAdmin(ModelView, model=HallTicket):
    name = "Hall ticket"
    name_plural = "Hall tickets"
    category = "Exams and attendance"
    column_list = [HallTicket.id, HallTicket.exam_id, HallTicket.student_id, HallTicket.ticket_no, HallTicket.is_eligible, HallTicket.generated_at]
    column_searchable_list = [HallTicket.ticket_no]


class LeaveRequestAdmin(ModelView, model=LeaveRequest):
    name = "Leave request"
    name_plural = "Leave requests"
    category = "Exams and attendance"
    column_list = [LeaveRequest.id, LeaveRequest.student_id, LeaveRequest.from_date, LeaveRequest.to_date, LeaveRequest.status, LeaveRequest.decided_by_user_id]
    column_searchable_list = [LeaveRequest.status]


class NoticeAdmin(ModelView, model=Notice):
    name = "Notice"
    name_plural = "Notices"
    category = "Exams and attendance"
    column_list = [Notice.id, Notice.title, Notice.audience, Notice.department_id, Notice.created_by_user_id, Notice.created_at]
    column_searchable_list = [Notice.title, Notice.audience]


def setup_admin(app) -> Admin:
    """Create and mount SQLAdmin on /admin."""
    authentication_backend = AdminAuth(secret_key=settings.SECRET_KEY)
    admin = Admin(
        app,
        engine,
        base_url="/admin",
        title="GIST SMS Admin",
        authentication_backend=authentication_backend,
    )

    # People
    admin.add_view(UserAdmin)
    admin.add_view(StudentAdmin)

    # Academics
    admin.add_view(DepartmentAdmin)
    admin.add_view(BatchAdmin)
    admin.add_view(SectionAdmin)
    admin.add_view(MentorGroupAdmin)
    admin.add_view(SubjectAdmin)
    admin.add_view(TeachingAssignmentAdmin)

    # Admissions
    admin.add_view(RegistrationAdmin)

    # Exams and attendance
    admin.add_view(AttendanceAdmin)
    admin.add_view(MarkAdmin)
    admin.add_view(ExamAdmin)
    admin.add_view(ExamScheduleAdmin)
    admin.add_view(HallTicketAdmin)
    admin.add_view(LeaveRequestAdmin)
    admin.add_view(NoticeAdmin)

    return admin
