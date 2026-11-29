"""Management dashboard.

Management sees the whole college: every department, every student and every
registration, plus a link to the SQLAdmin screens.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from sqlalchemy import func

from app.config import settings
from app.database import get_session
from app.deps import require_role
from app.models import (
    Department,
    Registration,
    RegistrationStatus,
    Role,
    Student,
    StudentStatus,
    User,
)


router = APIRouter(prefix="/management", tags=["Management"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def management_menu(active: str):
    return [
        {
            "label": "Dashboard",
            "url": "/management",
            "active": active == "dashboard",
        },
        {
            "label": "Admin",
            "url": "/admin",
            "active": active == "admin",
        },
        {
            "label": "Attendance reports",
            "url": "/management",
            "disabled": True,
            "tag": "Day 2",
        },
        {
            "label": "Results",
            "url": "/management",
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
        "menu_items": management_menu(active),
    }
    context.update(extra)
    return context


def status_value(status):
    return status.value if hasattr(status, "value") else status


@router.get("")
def management_dashboard(
    request: Request,
    user: User = Depends(require_role(Role.management)),
    session: Session = Depends(get_session),
):
    departments = session.exec(
        select(Department).order_by(Department.code)
    ).all()

    total_students = session.exec(
        select(func.count(Student.id)).where(
            Student.status == StudentStatus.active
        )
    ).one()

    # Students per admission year (year -> count).
    year_rows = session.exec(
        select(Student.admission_year, func.count(Student.id))
        .where(Student.status == StudentStatus.active)
        .group_by(Student.admission_year)
        .order_by(Student.admission_year)
    ).all()

    students_per_year = [
        {"year": row[0], "count": row[1]} for row in year_rows
    ]

    department_rows = []
    chart_rows = []

    for department in departments:
        students = session.exec(
            select(func.count(Student.id)).where(
                Student.department_id == department.id,
                Student.status == StudentStatus.active,
            )
        ).one()

        pending = session.exec(
            select(func.count(Registration.id)).where(
                Registration.department_id == department.id,
                Registration.status == RegistrationStatus.pending,
            )
        ).one()

        hod = (
            session.get(User, department.hod_user_id)
            if department.hod_user_id
            else None
        )

        department_rows.append(
            {
                "department": department,
                "hod_name": hod.full_name if hod else "Not assigned",
                "students": students,
                "pending": pending,
            }
        )

        chart_rows.append(
            {
                "code": department.code,
                "name": department.name,
                "students": students,
            }
        )

    total_pending = session.exec(
        select(func.count(Registration.id)).where(
            Registration.status == RegistrationStatus.pending
        )
    ).one()

    # Bar chart widths are percentages of the largest department.
    largest = max((row["students"] for row in chart_rows), default=0) or 1

    for row in chart_rows:
        row["percent"] = round((row["students"] / largest) * 100)

    return templates.TemplateResponse(
        request=request,
        name="management/dashboard.html",
        context=base_context(
            "Dashboard",
            user,
            "dashboard",
            stats={
                "students": total_students,
                "departments": len(departments),
                "pending_registrations": total_pending,
                "admission_year": settings.ADMISSION_YEAR,
                "students_this_year": sum(
                    row["count"]
                    for row in students_per_year
                    if row["year"] == settings.ADMISSION_YEAR
                ),
            },
            students_per_year=students_per_year,
            department_rows=department_rows,
            chart_rows=chart_rows,
        ),
    )
