"""External trainer dashboard.

Trainers see only the teaching assignments that belong to them.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from sqlalchemy import func

from app.database import get_session
from app.deps import require_role
from app.models import (
    Role,
    Section,
    Student,
    StudentStatus,
    Subject,
    TeachingAssignment,
    User,
)


router = APIRouter(prefix="/trainer", tags=["Trainer Dashboard"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def trainer_menu(active: str):
    return [
        {
            "label": "Dashboard",
            "url": "/trainer",
            "active": active == "dashboard",
        },
        {
            "label": "My subjects",
            "url": "/trainer",
            "active": active == "subjects",
        },
        {
            "label": "Mark attendance",
            "url": "/trainer",
            "disabled": True,
            "tag": "Day 2",
        },
        {
            "label": "Enter marks",
            "url": "/trainer",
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
        "menu_items": trainer_menu(active),
    }
    context.update(extra)
    return context


@router.get("")
def trainer_dashboard(
    request: Request,
    user: User = Depends(require_role(Role.trainer)),
    session: Session = Depends(get_session),
):
    assignments = session.exec(
        select(TeachingAssignment).where(
            TeachingAssignment.teacher_user_id == user.id
        )
    ).all()

    rows = []

    for assignment in assignments:
        subject = session.get(Subject, assignment.subject_id)
        section = session.get(Section, assignment.section_id)

        student_count = session.exec(
            select(func.count(Student.id)).where(
                Student.section_id == assignment.section_id,
                Student.status == StudentStatus.active,
            )
        ).one()

        rows.append(
            {
                "assignment": assignment,
                "subject": subject,
                "section": section,
                "section_name": section.name if section else "-",
                "student_count": student_count,
            }
        )

    total_students = sum(row["student_count"] for row in rows)

    return templates.TemplateResponse(
        request=request,
        name="trainer/dashboard.html",
        context=base_context(
            "Trainer Dashboard",
            user,
            "dashboard",
            rows=rows,
            assignment_count=len(rows),
            total_students=total_students,
        ),
    )
