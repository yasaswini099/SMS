"""Check that seeding twice produces identical data and that the roll counter
continues from the seeded students."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select
from sqlalchemy import func

from app.database import engine
from app.models.academics import Student, RollCounter, Department
from app.models.registration import Registration
from app.models.users import User
from app.services.roll_number import next_roll_number


def snapshot():
    with Session(engine) as session:
        students = session.exec(
            select(Student.roll_number, Student.full_name, Student.quota)
            .order_by(Student.roll_number)
        ).all()
        registrations = session.exec(
            select(
                Registration.reference_no,
                Registration.full_name,
                Registration.status,
            ).order_by(Registration.reference_no)
        ).all()
        counters = session.exec(
            select(
                RollCounter.department_id,
                RollCounter.admission_year,
                RollCounter.last_serial,
            ).order_by(RollCounter.department_id, RollCounter.admission_year)
        ).all()
        return students, registrations, counters


def run_seed():
    from scripts.seed import seed_demo_data

    seed_demo_data()


def main():
    print("First seed run...")
    run_seed()
    first = snapshot()

    print("Second seed run...")
    run_seed()
    second = snapshot()

    assert first[0] == second[0], "students differ between runs"
    assert first[1] == second[1], "registrations differ between runs"
    assert first[2] == second[2], "roll counters differ between runs"

    print(f"students identical: {len(first[0])} rows")
    print(f"registrations identical: {len(first[1])} rows")
    print("roll counters identical:", first[2][:3], "...")

    # The next real approval must get the next serial.
    with Session(engine) as session:
        department = session.exec(
            select(Department).where(Department.code == "CSE")
        ).first()
        counter = session.exec(
            select(RollCounter).where(
                RollCounter.department_id == department.id,
                RollCounter.admission_year == 2026,
            )
        ).first()
        last_serial = counter.last_serial
        session.rollback()

        expected = next_roll_number(session, department, 2026)
        print(
            f"CSE 2026 counter last_serial={last_serial} "
            f"-> next roll {expected}"
        )
        assert expected == f"26CSE{last_serial + 1:03d}"

    print("\nSeed repeatability and roll counter continuity: OK")


if __name__ == "__main__":
    main()
