
import sys
from pathlib import Path

# Add project root to Python path.
BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR))

from sqlmodel import Session, select

from app.database import engine, create_db_and_tables
from app.models.academics import Department


DEPARTMENTS = [
    ("CSE", "Computer Science and Engineering"),
    ("ECE", "Electronics and Communication Engineering"),
    ("EEE", "Electrical and Electronics Engineering"),
    ("MECH", "Mechanical Engineering"),
    ("CIVIL", "Civil Engineering"),
]


def seed_departments():

    create_db_and_tables()

    with Session(engine) as session:

        for code, name in DEPARTMENTS:

            existing = session.exec(
                select(Department).where(Department.code == code)
            ).first()

            if existing:
                continue

            session.add(Department(code=code, name=name))

        session.commit()

        departments = session.exec(
            select(Department).order_by(Department.name)
        ).all()

        for department in departments:
            print(department.id, department.code, department.name)


if __name__ == "__main__":
    seed_departments()
