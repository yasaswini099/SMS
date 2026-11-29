
import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func
from fastapi import APIRouter, Depends, Form, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.deps import require_role
from app.models import (
    Batch,
    Department,
    LeaveRequest,
    LeaveStatus,
    MentorGroup,
    Registration,
    RegistrationStatus,
    Role,
    Section,
    Student,
    Subject,
    User,
)
from app.services.approval import approve_registration


router = APIRouter(prefix="/hod", tags=["HOD Approvals"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)


STATUS_LABELS = {
    "pending": "Pending",
    "approved": "Approved",
    "correction": "Sent back",
    "rejected": "Rejected",
}

FILTERS = [
    ("all", "All"),
    ("pending", "Pending"),
    ("approved", "Approved"),
    ("correction", "Sent back"),
    ("rejected", "Rejected"),
]


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def get_status_value(status):

    return status.value if hasattr(status, "value") else status


def get_role_value(role):

    return role.value if hasattr(role, "value") else role


def hod_menu(pending_count, active):

    return [
        {
            "label": "Dashboard",
            "url": "/hod",
            "active": active == "dashboard",
        },
        {
            "label": "Registrations",
            "url": "/hod/registrations",
            "active": active == "registrations",
            "badge": pending_count,
        },
        {
            "label": "Students",
            "url": "/hod/students",
            "active": active == "students",
        },
        {
            "label": "Mentor groups",
            "url": "/hod/mentor-groups",
            "active": active == "mentor-groups",
        },
        {
            "label": "Subjects",
            "url": "/hod/subjects",
            "active": active == "subjects",
        },
        {
            "label": "Leave requests",
            "url": "/hod/leave-requests",
            "active": active == "leave-requests",
        },
    ]


def get_pending_count(session, user):

    if not user.department_id:
        return 0

    registrations = session.exec(
        select(Registration).where(
            Registration.department_id == user.department_id,
            Registration.status == RegistrationStatus.pending,
        )
    ).all()

    return len(registrations)


def base_context(page_title, user, active, pending_count, **extra):

    context = {
        "page_title": page_title,
        "user_name": user.full_name,
        "user_role": get_role_value(user.role),
        "menu_items": hod_menu(pending_count, active),
    }

    context.update(extra)

    return context


def get_department_registrations(session, user):

    if not user.department_id:
        return []

    return session.exec(
        select(Registration).where(
            Registration.department_id == user.department_id
        ).order_by(Registration.submitted_at.desc())
    ).all()


def get_owned_registration(session, registration_id, user):

    if not user.department_id:
        return None

    return session.exec(
        select(Registration).where(
            Registration.id == registration_id,
            Registration.department_id == user.department_id,
        )
    ).first()


def registration_year(registration):

    submitted_at = registration.submitted_at

    if hasattr(submitted_at, "year"):
        return submitted_at.year

    return str(submitted_at)[:4]


def document_count(registration):

    paths = [
        registration.photo_path,
        registration.marks_memo_path,
        registration.id_proof_path,
    ]

    count = 0

    for path in paths:
        if not path or not path.strip():
            continue

        file_path = BASE_DIR / path.lstrip("/")

        if file_path.is_file():
            count += 1

    return count


def get_kpis(registrations, department):

    kpis = {
        "pending": 0,
        "approved": 0,
        "intake": department.intake if department else 0,
        "correction": 0,
        "rejected": 0,
    }

    for registration in registrations:

        status = get_status_value(registration.status)

        if status in kpis:
            kpis[status] += 1

        if (
            status == "approved"
            and registration_year(registration) == settings.ADMISSION_YEAR
        ):
            kpis["approved_this_year"] = kpis.get(
                "approved_this_year", 0
            ) + 1

    kpis.setdefault("approved_this_year", 0)

    return kpis


def build_rows(registrations):

    rows = []

    for registration in registrations:

        status = get_status_value(registration.status)

        rows.append(
            {
                "registration": registration,
                "status": status,
                "status_label": STATUS_LABELS.get(
                    status,
                    status.title(),
                ),
                "doc_count": document_count(registration),
                "doc_total": 3,
                "can_act": status == "pending",
            }
        )

    return rows


def render_registrations(
    request,
    user,
    session,
    status_filter="all",
    error=None,
    status_code=200,
):

    pending_count = get_pending_count(session, user)
    department = None

    if user.department_id:
        department = session.get(Department, user.department_id)

    registrations = get_department_registrations(session, user)
    kpis = get_kpis(registrations, department)

    counts = {
        "all": len(registrations),
        "pending": kpis["pending"],
        "approved": kpis["approved"],
        "correction": kpis["correction"],
        "rejected": kpis["rejected"],
    }

    if status_filter == "all":
        visible = registrations
    else:
        visible = [
            registration
            for registration in registrations
            if get_status_value(registration.status) == status_filter
        ]

    return templates.TemplateResponse(
        request=request,
        name="hod/registrations.html",
        status_code=status_code,
        context=base_context(
            "Registrations",
            user,
            "registrations",
            pending_count,
            department=department,
            rows=build_rows(visible),
            filters=FILTERS,
            counts=counts,
            kpis=kpis,
            status_filter=status_filter,
            settings_year=settings.ADMISSION_YEAR,
            error=error,
        ),
    )


def render_detail(
    request,
    user,
    session,
    registration,
    error=None,
    status_code=200,
):

    pending_count = get_pending_count(session, user)
    department = session.get(
        Department,
        registration.department_id,
    )
    status = get_status_value(registration.status)

    return templates.TemplateResponse(
        request=request,
        name="hod/detail.html",
        status_code=status_code,
        context=base_context(
            "Application Details",
            user,
            "registrations",
            pending_count,
            registration=registration,
            department=department,
            status_value=status,
            status_label=STATUS_LABELS.get(status, status.title()),
            doc_count=document_count(registration),
            doc_total=3,
            can_act=status == "pending",
            error=error,
        ),
    )


def render_result(
    request,
    user,
    session,
    result=None,
    message=None,
    message_type="success",
    status_code=200,
):

    pending_count = get_pending_count(session, user)

    return templates.TemplateResponse(
        request=request,
        name="hod/result.html",
        status_code=status_code,
        context=base_context(
            "Decision Recorded",
            user,
            "registrations",
            pending_count,
            result=result,
            message=message,
            message_type=message_type,
        ),
    )


def not_found(request, user, session, message):

    return render_registrations(
        request,
        user,
        session,
        error=message,
        status_code=404,
    )


def already_decided(request, user, session, registration):

    status = get_status_value(registration.status)

    return render_result(
        request,
        user,
        session,
        message=(
            f"This application has already been "
            f"{STATUS_LABELS.get(status, status)}. "
            "No further action was taken."
        ),
        message_type="info",
    )


def get_department_students(session, department_id):
    """Students belonging to the HOD's own department."""

    if not department_id:
        return []

    return session.exec(
        select(Student)
        .where(Student.department_id == department_id)
        .order_by(Student.roll_number)
    ).all()


def get_department_sections(session, department_id):
    """Sections belonging to batches in the HOD's own department."""

    if not department_id:
        return []

    batch_ids = [
        batch.id
        for batch in session.exec(
            select(Batch).where(Batch.department_id == department_id)
        ).all()
    ]

    if not batch_ids:
        return []

    return session.exec(
        select(Section)
        .where(Section.batch_id.in_(batch_ids))
        .order_by(Section.name)
    ).all()


def count_students(session, field, value):
    return session.exec(
        select(func.count(Student.id)).where(field == value)
    ).one()


def render_simple_page(
    request,
    user,
    session,
    template_name,
    page_title,
    active,
    **extra,
):
    """Render a department-scoped HOD page with the standard menu."""

    pending_count = get_pending_count(session, user)

    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=base_context(
            page_title,
            user,
            active,
            pending_count,
            department=(
                session.get(Department, user.department_id)
                if user.department_id
                else None
            ),
            **extra,
        ),
    )


# --------------------------------------------------
# ROUTES
# --------------------------------------------------

@router.get("")
def hod_dashboard(
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):
    department = (
        session.get(Department, user.department_id)
        if user.department_id
        else None
    )

    registrations = get_department_registrations(session, user)
    kpis = get_kpis(registrations, department)

    students = get_department_students(session, user.department_id)
    sections = get_department_sections(session, user.department_id)

    section_ids = [section.id for section in sections]
    groups = (
        session.exec(
            select(MentorGroup)
            .where(MentorGroup.section_id.in_(section_ids))
            .order_by(MentorGroup.name)
        ).all()
        if section_ids
        else []
    )

    subjects = (
        session.exec(
            select(Subject)
            .where(Subject.department_id == user.department_id)
            .order_by(Subject.year, Subject.semester, Subject.code)
        ).all()
        if user.department_id
        else []
    )

    student_ids = [student.id for student in students]
    leave_requests = (
        session.exec(
            select(LeaveRequest)
            .where(LeaveRequest.student_id.in_(student_ids))
            .order_by(LeaveRequest.from_date.desc())
        ).all()
        if student_ids
        else []
    )

    pending_leaves = len(
        [
            item
            for item in leave_requests
            if get_status_value(item.status) == LeaveStatus.pending.value
        ]
    )

    # All HOD "openings" are shown together, side by side, on the dashboard.
    openings = [
        {
            "label": "Dashboard",
            "url": "/hod",
            "count": None,
            "description": "Overview of your department",
            "icon": "D",
        },
        {
            "label": "Registrations",
            "url": "/hod/registrations",
            "count": kpis["pending"],
            "count_label": "pending",
            "description": "Review and decide applications",
            "icon": "R",
        },
        {
            "label": "Students",
            "url": "/hod/students",
            "count": len(students),
            "count_label": "students",
            "description": "Admitted students in your branch",
            "icon": "S",
        },
        {
            "label": "Mentor groups",
            "url": "/hod/mentor-groups",
            "count": len(groups),
            "count_label": "groups",
            "description": "Sections and assigned mentors",
            "icon": "M",
        },
        {
            "label": "Subjects",
            "url": "/hod/subjects",
            "count": len(subjects),
            "count_label": "subjects",
            "description": "Courses offered by your branch",
            "icon": "B",
        },
        {
            "label": "Leave requests",
            "url": "/hod/leave-requests",
            "count": pending_leaves,
            "count_label": "pending",
            "description": "Student leave applications",
            "icon": "L",
        },
    ]

    # Section summary for this department: student count and mentor names.
    section_rows = []
    students_without_mentor = 0

    for section in sections:
        section_students = [
            student
            for student in students
            if student.section_id == section.id
        ]

        section_groups = [
            group
            for group in groups
            if group.section_id == section.id
        ]

        mentor_names = []

        for group in section_groups:
            mentor = session.get(User, group.mentor_user_id)

            if mentor:
                mentor_names.append(mentor.full_name)

        unassigned = [
            student
            for student in section_students
            if not student.mentor_group_id
        ]

        students_without_mentor += len(unassigned)

        section_rows.append(
            {
                "section": section,
                "student_count": len(section_students),
                "mentor_names": mentor_names,
                "group_count": len(section_groups),
                "unassigned_count": len(unassigned),
            }
        )

    return render_simple_page(
        request,
        user,
        session,
        "hod/dashboard.html",
        "Dashboard",
        "dashboard",
        kpis=kpis,
        openings=openings,
        recent_rows=build_rows(registrations[:5]),
        admission_year=settings.ADMISSION_YEAR,
        section_rows=section_rows,
        students_without_mentor=students_without_mentor,
        department_students=len(students),
        department_sections=len(sections),
        department_groups=len(groups),
        registrations_total=len(registrations),
    )


@router.get("/students")
def students_page(
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):
    students = get_department_students(session, user.department_id)

    rows = []

    for student in students:
        section = (
            session.get(Section, student.section_id)
            if student.section_id
            else None
        )
        group = (
            session.get(MentorGroup, student.mentor_group_id)
            if student.mentor_group_id
            else None
        )
        mentor = (
            session.get(User, group.mentor_user_id)
            if group and group.mentor_user_id
            else None
        )

        rows.append(
            {
                "student": student,
                "section_name": section.name if section else "-",
                "group_name": group.name if group else "Not assigned",
                "mentor_name": mentor.full_name if mentor else "Not assigned",
            }
        )

    return render_simple_page(
        request,
        user,
        session,
        "hod/students.html",
        "Students",
        "students",
        rows=rows,
    )


@router.get("/mentor-groups")
def mentor_groups_page(
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):
    sections = get_department_sections(session, user.department_id)
    section_map = {section.id: section for section in sections}

    section_ids = [section.id for section in sections]
    groups = (
        session.exec(
            select(MentorGroup)
            .where(MentorGroup.section_id.in_(section_ids))
            .order_by(MentorGroup.name)
        ).all()
        if section_ids
        else []
    )

    rows = []

    for group in groups:
        section = section_map.get(group.section_id)
        mentor = session.get(User, group.mentor_user_id)

        rows.append(
            {
                "group": group,
                "section_name": section.name if section else "-",
                "mentor_name": (
                    mentor.full_name if mentor else "Not assigned"
                ),
                "student_count": count_students(
                    session,
                    Student.mentor_group_id,
                    group.id,
                ),
            }
        )

    return render_simple_page(
        request,
        user,
        session,
        "hod/mentor_groups.html",
        "Mentor groups",
        "mentor-groups",
        rows=rows,
        sections=sections,
    )


@router.get("/subjects")
def subjects_page(
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):
    subjects = (
        session.exec(
            select(Subject)
            .where(Subject.department_id == user.department_id)
            .order_by(Subject.year, Subject.semester, Subject.code)
        ).all()
        if user.department_id
        else []
    )

    return render_simple_page(
        request,
        user,
        session,
        "hod/subjects.html",
        "Subjects",
        "subjects",
        subjects=subjects,
    )


@router.get("/leave-requests")
def leave_requests_page(
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):
    students = get_department_students(session, user.department_id)
    student_map = {student.id: student for student in students}
    student_ids = [student.id for student in students]

    requests = (
        session.exec(
            select(LeaveRequest)
            .where(LeaveRequest.student_id.in_(student_ids))
            .order_by(LeaveRequest.from_date.desc())
        ).all()
        if student_ids
        else []
    )

    rows = []

    for item in requests:
        student = student_map.get(item.student_id)

        rows.append(
            {
                "request": item,
                "student_name": (
                    student.full_name if student else "Unknown student"
                ),
                "roll_number": (
                    student.roll_number if student else "-"
                ),
                "status_label": get_status_value(item.status).title(),
            }
        )

    return render_simple_page(
        request,
        user,
        session,
        "hod/leave_requests.html",
        "Leave requests",
        "leave-requests",
        rows=rows,
    )


@router.get("/registrations")
def registrations_page(
    request: Request,
    status: str = "all",
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):

    allowed = {value for value, _ in FILTERS}

    if status not in allowed:
        status = "all"

    return render_registrations(
        request,
        user,
        session,
        status_filter=status,
    )


@router.get("/registrations/{registration_id}")
def registration_detail(
    registration_id: int,
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):

    registration = get_owned_registration(
        session,
        registration_id,
        user,
    )

    if not registration:
        return not_found(
            request,
            user,
            session,
            "This registration is not in your department.",
        )

    return render_detail(
        request,
        user,
        session,
        registration,
    )


@router.post("/registrations/{registration_id}/approve")
def approve(
    registration_id: int,
    request: Request,
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):

    registration = get_owned_registration(
        session,
        registration_id,
        user,
    )

    if not registration:
        return not_found(
            request,
            user,
            session,
            "This registration is not in your department.",
        )

    if get_status_value(registration.status) != "pending":
        return already_decided(request, user, session, registration)

    try:
        # The service owns the transaction: it commits once on success and
        # rolls back every change if any step fails.
        result = approve_registration(
            session,
            registration,
            user,
        )

    except ValueError as error:

        return render_detail(
            request,
            user,
            session,
            registration,
            error=str(error),
            status_code=400,
        )

    except Exception:

        logging.exception("Registration approval failed")

        return render_detail(
            request,
            user,
            session,
            registration,
            error="Unable to approve this application. Please try again.",
            status_code=500,
        )

    return render_result(
        request,
        user,
        session,
        result=result,
    )


@router.post("/registrations/{registration_id}/reject")
def reject(
    registration_id: int,
    request: Request,
    remarks: str = Form(""),
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):

    registration = get_owned_registration(
        session,
        registration_id,
        user,
    )

    if not registration:
        return not_found(
            request,
            user,
            session,
            "This registration is not in your department.",
        )

    if get_status_value(registration.status) != "pending":
        return already_decided(request, user, session, registration)

    remarks = remarks.strip()

    if not remarks:
        return render_detail(
            request,
            user,
            session,
            registration,
            error="Remarks are required to reject an application.",
            status_code=400,
        )

    registration.status = RegistrationStatus.rejected
    registration.hod_remarks = remarks
    registration.decided_at = datetime.now(timezone.utc)
    registration.decided_by_user_id = user.id

    session.add(registration)
    session.commit()

    return render_result(
        request,
        user,
        session,
        message=(
            f"{registration.full_name}'s application has been rejected."
        ),
        message_type="danger",
    )


@router.post("/registrations/{registration_id}/correction")
def send_back(
    registration_id: int,
    request: Request,
    remarks: str = Form(""),
    user: User = Depends(require_role(Role.hod)),
    session: Session = Depends(get_session),
):

    registration = get_owned_registration(
        session,
        registration_id,
        user,
    )

    if not registration:
        return not_found(
            request,
            user,
            session,
            "This registration is not in your department.",
        )

    if get_status_value(registration.status) != "pending":
        return already_decided(request, user, session, registration)

    remarks = remarks.strip()

    if not remarks:
        return render_detail(
            request,
            user,
            session,
            registration,
            error=(
                "Remarks are required to send an application back "
                "for correction."
            ),
            status_code=400,
        )

    registration.status = RegistrationStatus.correction
    registration.hod_remarks = remarks
    registration.decided_at = datetime.now(timezone.utc)
    registration.decided_by_user_id = user.id

    session.add(registration)
    session.commit()

    return render_result(
        request,
        user,
        session,
        message=(
            f"{registration.full_name}'s application has been sent "
            "back for correction."
        ),
        message_type="warning",
    )
