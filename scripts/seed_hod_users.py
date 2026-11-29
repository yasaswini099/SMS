
import sys
from pathlib import Path

# Add project root to Python path.
BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR))

from sqlmodel import Session, select

from app.database import engine, create_db_and_tables
from app.models.academics import Department
from app.models.users import Role, User
from app.security import hash_password


HOD_PASSWORD = "Hod@123"
MENTOR_PASSWORD = "Mentor@123"


def get_or_create_user(session, username, full_name, email, password, role, department_id):

    user = session.exec(
        select(User).where(User.username == username)
    ).first()

    if user:
        return user

    user = User(
        username=username,
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role=role,
        department_id=department_id,
        is_active=True,
        must_change_password=False,
    )
    session.add(user)
    session.flush()

    return user


def seed_hod_users():

    create_db_and_tables()

    with Session(engine) as session:

        departments = session.exec(
            select(Department).order_by(Department.id)
        ).all()

        if not departments:
            print("No departments found. Run scripts/seed_departments.py first.")
            return

        for department in departments:

            code = department.code.lower()

            hod = get_or_create_user(
                session,
                username=f"hod.{code}@college.edu",
                full_name=f"{department.code} HOD",
                email=f"hod.{code}@college.edu",
                password=HOD_PASSWORD,
                role=Role.hod,
                department_id=department.id,
            )

            mentor = get_or_create_user(
                session,
                username=f"mentor.{code}@college.edu",
                full_name=f"{department.code} Mentor",
                email=f"mentor.{code}@college.edu",
                password=MENTOR_PASSWORD,
                role=Role.mentor,
                department_id=department.id,
            )

            department.hod_user_id = hod.id
            session.add(department)

            print(
                f"{department.code}: HOD {hod.username} / {HOD_PASSWORD} | "
                f"Mentor {mentor.username} / {MENTOR_PASSWORD}"
            )

        session.commit()


if __name__ == "__main__":
    seed_hod_users()
