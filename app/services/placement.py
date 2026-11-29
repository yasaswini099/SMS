"""
Placement helpers used during approval.

These are plain functions: no HTTP/FastAPI objects are used here, so they can
be exercised directly from tests with an in-memory database.
"""

from string import ascii_uppercase

from sqlalchemy import func
from sqlmodel import Session, select

from app.models.academics import Batch, Department, MentorGroup, Section
from app.models.users import User
from app.models.academics import Student


MENTOR_GROUP_CAPACITY = 30
SECTION_CAPACITY = 60


def get_or_create_batch(
    session: Session,
    department: Department,
    admission_year: int,
) -> Batch:
    """Return the batch for a department/year, creating it when missing."""

    batch = session.exec(
        select(Batch).where(
            Batch.department_id == department.id,
            Batch.start_year == admission_year,
        )
    ).first()

    if batch is None:
        batch = Batch(
            department_id=department.id,
            start_year=admission_year,
            end_year=admission_year + 4,
        )
        session.add(batch)
        session.flush()

    return batch


def _student_count(session: Session, field, value) -> int:
    """Count students assigned to a section or mentor group."""

    return session.exec(
        select(func.count(Student.id)).where(field == value)
    ).one()


def _next_section_name(existing_names) -> str:
    """Pick the next free section letter (A, B, C, ...)."""

    used = set(existing_names)

    for letter in ascii_uppercase:
        if letter not in used:
            return letter

    return f"SEC{len(used) + 1}"


def pick_section(session: Session, batch: Batch) -> Section:
    """
    Return the least-populated section that still has space.

    When every existing section is full, the next section (A, B, C, ...) is
    created with year 1 and semester 1 and returned.
    """

    sections = session.exec(
        select(Section)
        .where(Section.batch_id == batch.id)
        .order_by(Section.name)
    ).all()

    best_section = None
    best_count = None

    for section in sections:
        count = _student_count(session, Student.section_id, section.id)

        if count >= section.capacity:
            continue

        if best_section is None or count < best_count:
            best_section = section
            best_count = count

    if best_section is not None:
        return best_section

    section = Section(
        batch_id=batch.id,
        name=_next_section_name([item.name for item in sections]),
        current_year=1,
        current_semester=1,
        capacity=SECTION_CAPACITY,
    )
    session.add(section)
    session.flush()

    return section


def pick_mentor_group(
    session: Session,
    section: Section,
) -> MentorGroup | None:
    """
    Return the mentor group in this section with fewer than 30 students,
    choosing the one with the fewest students.

    Returns None when no group has space; the approval result then asks the
    HOD to create a new mentor group for this section.
    """

    groups = session.exec(
        select(MentorGroup)
        .where(MentorGroup.section_id == section.id)
        .order_by(MentorGroup.name)
    ).all()

    best_group = None
    best_count = None

    for group in groups:
        count = _student_count(
            session,
            Student.mentor_group_id,
            group.id,
        )

        if count >= MENTOR_GROUP_CAPACITY:
            continue

        if best_group is None or count < best_count:
            best_group = group
            best_count = count

    return best_group


def get_mentor_name(
    session: Session,
    group: MentorGroup | None,
) -> str | None:
    """Resolve the mentor's display name for a group, if available."""

    if group is None:
        return None

    mentor = session.get(User, group.mentor_user_id)

    if mentor is None:
        return None

    return mentor.full_name
