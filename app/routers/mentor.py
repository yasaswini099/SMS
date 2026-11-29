"""Mentor dashboard.

Mentors see only their own mentor group and the students inside it.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.database import get_session
from app.deps import require_role
from app.models import (
    MentorGroup,
    Role,
    Section,
    Student,
    StudentStatus,
    User,
)


router = APIRouter(prefix="/mentor", tags=["Mentor Dashboard"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(directory=BASE_DIR / "templates")


MENTOR_GROUP_CAPACITY = 30


def mentor_menu(active: str):
    return [
        {
            "label": "Dashboard",
            "url": "/mentor",
            "active": active == "dashboard",
        },
        {
            "label": "My students",
            "url": "/mentor",
            "active": active == "students",
        },
        {
            "label": "Mark attendance",
            "url": "/mentor",
            "disabled": True,
            "tag": "Day 2",
        },
        {
            "label": "Leave requests",
            "url": "/mentor",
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
        "menu_items": mentor_menu(active),
    }
    context.update(extra)
    return context


@router.get("")
def mentor_dashboard(
    request: Request,
    user: User = Depends(require_role(Role.mentor)),
    session: Session = Depends(get_session),
):
    groups = session.exec(
        select(MentorGroup).where(MentorGroup.mentor_user_id == user.id)
    ).all()

    group_rows = []
    all_students = []

    for group in groups:
        section = session.get(Section, group.section_id)

        students = session.exec(
            select(Student)
            .where(
                Student.mentor_group_id == group.id,
                Student.status == StudentStatus.active,
            )
            .order_by(Student.roll_number)
        ).all()

        all_students.extend(students)

        group_rows.append(
            {
                "group": group,
                "section": section,
                "section_name": section.name if section else "-",
                "student_count": len(students),
                "capacity": group.capacity or MENTOR_GROUP_CAPACITY,
            }
        )

    primary = group_rows[0] if group_rows else None

    return templates.TemplateResponse(
        request=request,
        name="mentor/dashboard.html",
        context=base_context(
            "Mentor Dashboard",
            user,
            "dashboard",
            groups=group_rows,
            primary=primary,
            students=all_students,
            student_count=len(all_students),
        ),
    )
