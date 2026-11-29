"""
Roll number generation.

A dedicated RollCounter table is used instead of counting or taking MAX() of
Student rows because students can be dropped, deleted or migrated between
batches. Counting live rows can therefore reuse a serial that was already
issued, and two concurrent approvals can read the same count and hand out the
same roll number. A counter row keyed by (department_id, admission_year) is
incremented inside the approval transaction, so serials stay unique, keep
increasing, and survive student deletions.
"""

from sqlmodel import Session, select

from app.models.academics import Department, RollCounter


def next_roll_number(
    session: Session,
    department: Department,
    admission_year: int,
) -> str:
    """
    Reserve the next serial for this department and year and return a roll
    number such as "26CSE115".
    """

    counter = session.exec(
        select(RollCounter).where(
            RollCounter.department_id == department.id,
            RollCounter.admission_year == admission_year,
        )
    ).first()

    if counter is None:
        counter = RollCounter(
            department_id=department.id,
            admission_year=admission_year,
            last_serial=0,
        )
        session.add(counter)
        session.flush()

    counter.last_serial += 1
    session.add(counter)
    session.flush()

    serial = counter.last_serial
    year_label = f"{admission_year % 100:02d}"

    return f"{year_label}{department.code}{serial:03d}"
