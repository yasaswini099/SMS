"""Student dashboard and attendance view.

Students see only their own data.
"""

import calendar
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.database import get_session
from app.deps import require_role
from app.models import (
    Attendance,
    AttendanceStatus,
    Batch,
    Department,
    LeaveRequest,
    LeaveStatus,
    MentorGroup,
    Notice,
    Role,
    Section,
    Student,
    Subject,
    User,
)


router = APIRouter(prefix="/student", tags=["Student Dashboard"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def student_menu(active: str):
    return [
        {
            "label": "Dashboard",
            "url": "/student",
            "active": active == "dashboard",
        },
        {
            "label": "My details",
            "url": "/student#my-details",
            "active": active == "details",
        },
        {
            "label": "Attendance",
            "url": "/student/attendance",
            "active": active == "attendance",
        },
        {
            "label": "Results",
            "url": "/student",
            "disabled": True,
            "tag": "Day 3",
        },
    ]


def base_context(page_title: str, user: User, active: str, **extra):
    context = {
        "page_title": page_title,
        "user_name": user.full_name,
        "user_role": (
            user.role.value if hasattr(user.role, "value") else user.role
        ),
        "menu_items": student_menu(active),
    }
    context.update(extra)
    return context


def not_allowed(request: Request, user: User):
    return templates.TemplateResponse(
        request=request,
        name="403.html",
        status_code=403,
        context={
            "title": "Not Allowed",
            "message": "not allowed",
            "home_url": "/student",
        },
    )


def get_current_student(session: Session, user: User):
    return session.exec(select(Student).where(Student.user_id == user.id)).first()


def status_value(status):
    return status.value if hasattr(status, "value") else status


def compute_attendance_summary(records):
    held = len(records)
    present = sum(1 for r in records if status_value(r.status) != "absent")
    absent = sum(1 for r in records if status_value(r.status) == "absent")
    late = sum(1 for r in records if status_value(r.status) == "late")
    percentage = (present / held * 100) if held else 0.0
    return {
        "held": held,
        "present": present,
        "absent": absent,
        "late": late,
        "percentage": percentage,
    }


def periods_to_reach_75(present, held):
    # Find smallest n >= 0 with (present + n) / (held + n) >= 0.75
    n = 0
    while True:
        if (present + n) / (held + n) >= 0.75:
            return n
        n += 1
        if n > 10000:
            return n


def periods_can_miss(present, held):
    # Largest m >= 0 with present / (held + m) >= 0.75
    if held == 0:
        return 0
    m = 0
    while present / (held + m + 1) >= 0.75:
        m += 1
        if m > 10000:
            break
    return m


def get_student_subjects(session: Session, student: Student, section: Section | None):
    """Phase 1: fixed timetable - period 1=subject 1, ..., period 6=subject 6."""
    if section is None:
        return []
    # Prefer subjects matching section current year/semester.
    subjects = session.exec(
        select(Subject)
        .where(
            Subject.department_id == student.department_id,
            Subject.year == section.current_year,
            Subject.semester == section.current_semester,
        )
        .order_by(Subject.code)
    ).all()
    if subjects:
        return subjects[:6]
    # Fallback for seeded data where section semester may not match subject semester.
    subjects = session.exec(
        select(Subject)
        .where(
            Subject.department_id == student.department_id,
            Subject.year == section.current_year,
        )
        .order_by(Subject.semester, Subject.code)
    ).all()
    return subjects[:6]


@router.get("")
def student_dashboard(
    request: Request,
    user: User = Depends(require_role(Role.student)),
    session: Session = Depends(get_session),
):
    student = session.exec(
        select(Student).where(Student.user_id == user.id)
    ).first()

    if student is None:
        return templates.TemplateResponse(
            request=request,
            name="student/dashboard.html",
            context=base_context(
                "Student Dashboard",
                user,
                "dashboard",
                student=None,
                department=None,
                section=None,
                batch=None,
                mentor_group=None,
                mentor=None,
                notice=None,
                attendance_summary=None,
            ),
        )

    department = session.get(Department, student.department_id)
    section = session.get(Section, student.section_id)
    batch = session.get(Batch, student.batch_id)

    mentor_group = None
    mentor = None

    if student.mentor_group_id:
        mentor_group = session.get(MentorGroup, student.mentor_group_id)

        if mentor_group:
            mentor = session.get(User, mentor_group.mentor_user_id)

    notices = session.exec(select(Notice).order_by(Notice.created_at.desc())).all()
    visible_notices = []
    for n in notices:
        audience = status_value(n.audience)
        if audience == "all":
            visible_notices.append(n)
        elif audience == "department" and n.department_id == student.department_id:
            visible_notices.append(n)
        elif audience == "section" and n.section_id == student.section_id:
            visible_notices.append(n)
        elif audience == "role" and status_value(n.role) == "student":
            visible_notices.append(n)
    notice = visible_notices[0] if visible_notices else None

    attendance_records = session.exec(
        select(Attendance).where(Attendance.student_id == student.id)
    ).all()
    attendance_summary = compute_attendance_summary(attendance_records)

    return templates.TemplateResponse(
        request=request,
        name="student/dashboard.html",
        context=base_context(
            "Student Dashboard",
            user,
            "dashboard",
            student=student,
            department=department,
            section=section,
            batch=batch,
            mentor_group=mentor_group,
            mentor=mentor,
            notice=notice,
            notices=visible_notices[:5],
            attendance_summary=attendance_summary,
        ),
    )


@router.get("/attendance", response_class=HTMLResponse)
def student_attendance(
    request: Request,
    month: str | None = None,
    selected: str | None = None,
    user: User = Depends(require_role(Role.student)),
    session: Session = Depends(get_session),
):
    student = get_current_student(session, user)
    if student is None:
        return not_allowed(request, user)

    section = session.get(Section, student.section_id)
    subjects = get_student_subjects(session, student, section)

    records = session.exec(
        select(Attendance)
        .where(Attendance.student_id == student.id)
        .order_by(Attendance.date.desc(), Attendance.period)
    ).all()

    summary = compute_attendance_summary(records)
    pct = summary["percentage"]
    below_75 = summary["held"] > 0 and pct < 75
    can_miss = periods_can_miss(summary["present"], summary["held"]) if not below_75 else 0
    must_attend = periods_to_reach_75(summary["present"], summary["held"]) if below_75 else 0

    # Subject-wise: period 1 = subject 1, etc.
    subject_rows = []
    for idx, subject in enumerate(subjects, start=1):
        subj_records = [r for r in records if r.period == idx]
        held = len(subj_records)
        attended = sum(1 for r in subj_records if status_value(r.status) != "absent")
        spct = (attended / held * 100) if held else 0.0
        subject_rows.append(
            {
                "subject": subject,
                "period": idx,
                "held": held,
                "attended": attended,
                "percentage": spct,
                "below_75": held > 0 and spct < 75,
            }
        )

    # Leave dates for this student (approved leave counts as absent per SA-15).
    leave_rows = session.exec(
        select(LeaveRequest).where(
            LeaveRequest.student_id == student.id,
            LeaveRequest.status == LeaveStatus.approved,
        )
    ).all()
    leave_dates = set()
    for lr in leave_rows:
        cur = lr.from_date
        while cur <= lr.to_date:
            leave_dates.add(cur)
            cur = date.fromordinal(cur.toordinal() + 1)

    # Calendar month
    today = date.today()
    if month:
        try:
            first_day = datetime.strptime(month + "-01", "%Y-%m-%d").date()
        except ValueError:
            first_day = today.replace(day=1)
    else:
        first_day = today.replace(day=1)

    cal = calendar.Calendar(firstweekday=6)  # Sunday start
    month_days = cal.monthdatescalendar(first_day.year, first_day.month)

    records_by_date = {}
    for r in records:
        records_by_date.setdefault(r.date, []).append(r)

    calendar_cells = []
    for week in month_days:
        week_cells = []
        for day in week:
            in_month = day.month == first_day.month
            day_records = records_by_date.get(day, [])
            is_sunday = day.weekday() == 6
            has_classes = len(day_records) > 0
            status_class = "cal-grey"
            status_label = "No classes"
            if not in_month:
                status_class = "cal-outside"
                status_label = ""
            elif is_sunday and not has_classes:
                status_class = "cal-grey"
                status_label = "Sunday"
            elif has_classes:
                absent_count = sum(1 for r in day_records if status_value(r.status) == "absent")
                if absent_count == 0:
                    status_class = "cal-green"
                    status_label = "Present all periods"
                elif absent_count == len(day_records):
                    status_class = "cal-red"
                    status_label = "Absent all day"
                else:
                    status_class = "cal-amber"
                    status_label = "Absent some periods"
            elif day in leave_dates:
                status_class = "cal-red"
                status_label = "Leave"

            week_cells.append(
                {
                    "date": day,
                    "in_month": in_month,
                    "status_class": status_class,
                    "status_label": status_label,
                    "has_classes": has_classes,
                    "is_leave": day in leave_dates,
                }
            )
        calendar_cells.append(week_cells)

    prev_month = (first_day.replace(day=1) - date.resolution).replace(day=1)
    next_month = (first_day.replace(day=28) + date.resolution * 4).replace(day=1)

    selected_date = None
    selected_periods = []
    if selected:
        try:
            selected_date = datetime.strptime(selected, "%Y-%m-%d").date()
        except ValueError:
            selected_date = None

    if selected_date:
        day_records = {r.period: r for r in records_by_date.get(selected_date, [])}
        for idx, subject in enumerate(subjects, start=1):
            rec = day_records.get(idx)
            st = status_value(rec.status) if rec else None
            if st == "present":
                label = "Present"
            elif st == "late":
                label = "Late"
            elif st == "absent":
                label = "Absent"
            else:
                label = "No record"
            selected_periods.append(
                {
                    "period": idx,
                    "subject": subject.name,
                    "status": label,
                    "is_leave": selected_date in leave_dates and st == "absent",
                }
            )

    notices = session.exec(select(Notice).order_by(Notice.created_at.desc())).all()
    visible_notices = []
    for n in notices:
        audience = status_value(n.audience)
        if audience == "all":
            visible_notices.append(n)
        elif audience == "department" and n.department_id == student.department_id:
            visible_notices.append(n)
        elif audience == "section" and n.section_id == student.section_id:
            visible_notices.append(n)
        elif audience == "role" and status_value(n.role) == "student":
            visible_notices.append(n)

    return templates.TemplateResponse(
        request=request,
        name="student/attendance.html",
        context=base_context(
            "Attendance",
            user,
            "attendance",
            student=student,
            section=section,
            subjects=subjects,
            summary=summary,
            below_75=below_75,
            can_miss=can_miss,
            must_attend=must_attend,
            subject_rows=subject_rows,
            calendar_cells=calendar_cells,
            month=first_day,
            prev_month=prev_month.strftime("%Y-%m"),
            next_month=next_month.strftime("%Y-%m"),
            selected_date=selected_date,
            selected_periods=selected_periods,
            leave_dates=leave_dates,
            notices=visible_notices[:5],
        ),
    )


@router.get("/attendance/student/{student_id}")
def student_attendance_block_other(
    student_id: int,
    request: Request,
    user: User = Depends(require_role(Role.student)),
    session: Session = Depends(get_session),
):
    student = get_current_student(session, user)
    if student is None or student.id != student_id:
        return not_allowed(request, user)
    # Own ID - redirect to canonical page.
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/student/attendance", status_code=303)
