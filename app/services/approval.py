"""
Approval business logic.

Plain functions only: this module knows nothing about FastAPI requests,
responses or templates. The caller passes SQLModel objects and gets a dict
back, which makes the flow easy to unit test with an in-memory database.
"""

import secrets
import string
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.config import settings
from app.models.academics import Department, Student, StudentStatus
from app.models.registration import Registration, RegistrationStatus
from app.models.users import Role, User
from app.security import hash_password
from app.services.placement import (
    get_mentor_name,
    get_or_create_batch,
    pick_mentor_group,
    pick_section,
)
from app.services.roll_number import next_roll_number


TEMP_PASSWORD_LENGTH = 8
NO_MENTOR_GROUP_WARNING = "Create a new mentor group for this section"


def generate_temporary_password(length: int = TEMP_PASSWORD_LENGTH) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def unique_user_email(
    session: Session,
    preferred_email: str,
    roll_number: str,
) -> str:
    """Keep the applicant's email unless another account already uses it."""

    preferred = (preferred_email or "").strip().lower()

    if preferred:
        exists = session.exec(
            select(User).where(User.email == preferred)
        ).first()

        if not exists:
            return preferred

    candidate = f"{roll_number.lower()}@college.edu"
    suffix = 1

    while session.exec(
        select(User).where(User.email == candidate)
    ).first():
        candidate = f"{roll_number.lower()}{suffix}@college.edu"
        suffix += 1

    return candidate


def _status_value(status) -> str:
    return status.value if hasattr(status, "value") else status


def approve_registration(
    session: Session,
    registration: Registration,
    hod_user: User,
) -> dict:
    """
    Approve one pending registration.

    Creates the student account, student record and roll number, then marks
    the registration approved. Everything happens in one transaction: the
    session is committed once on success and rolled back on any failure.
    """

    try:
        status = _status_value(registration.status)

        if status != RegistrationStatus.pending.value:
            raise ValueError("Only pending registrations can be approved.")

        department = session.get(Department, registration.department_id)

        if department is None:
            raise ValueError("The selected branch could not be found.")

        if hod_user is None or not hod_user.is_active:
            raise ValueError("The approving HOD account is not active.")

        if hod_user.department_id != department.id:
            raise ValueError(
                "You can only approve registrations for your own department."
            )

        admission_year = settings.ADMISSION_YEAR

        batch = get_or_create_batch(
            session,
            department,
            admission_year,
        )
        section = pick_section(session, batch)
        group = pick_mentor_group(session, section)

        roll_number = next_roll_number(
            session,
            department,
            admission_year,
        )

        if session.exec(
            select(User).where(User.username == roll_number)
        ).first():
            raise ValueError(
                "A user with this roll number already exists. "
                "Please contact management."
            )

        temporary_password = generate_temporary_password()

        student_user = User(
            username=roll_number,
            full_name=registration.full_name,
            email=unique_user_email(
                session,
                registration.email,
                roll_number,
            ),
            password_hash=hash_password(temporary_password),
            role=Role.student,
            department_id=department.id,
            is_active=True,
            must_change_password=True,
        )
        session.add(student_user)
        session.flush()

        student = Student(
            user_id=student_user.id,
            roll_number=roll_number,
            full_name=registration.full_name,
            dob=registration.dob,
            gender=registration.gender,
            phone=registration.phone,
            email=registration.email,
            parent_name=registration.parent_name,
            department_id=department.id,
            batch_id=batch.id,
            section_id=section.id,
            mentor_group_id=group.id if group is not None else None,
            quota=registration.quota,
            admission_year=admission_year,
            status=StudentStatus.active,
        )
        session.add(student)
        session.flush()

        registration.status = RegistrationStatus.approved
        registration.student_id = student.id
        registration.decided_at = datetime.now(timezone.utc)
        registration.decided_by_user_id = hod_user.id
        session.add(registration)

        year_label = f"{admission_year % 100:02d}"
        serial_label = roll_number[len(year_label) + len(department.code):]

        result = {
            "student_id": student.id,
            "full_name": registration.full_name,
            "branch_code": department.code,
            "branch_name": department.name,
            "admission_year": admission_year,
            "year_label": year_label,
            "serial": int(serial_label),
            "serial_label": serial_label,
            "roll_number": roll_number,
            "username": roll_number,
            "temporary_password": temporary_password,
            "section_name": section.name,
            "mentor_group_name": group.name if group is not None else None,
            "mentor_name": get_mentor_name(session, group),
            "warning": (
                NO_MENTOR_GROUP_WARNING if group is None else None
            ),
        }

        session.commit()

        return result

    except Exception:
        session.rollback()
        raise
