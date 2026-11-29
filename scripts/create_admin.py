
import sys
from pathlib import Path

# Add project root to Python path.
BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR))

from sqlmodel import Session, select

from app.database import engine, create_db_and_tables
from app.models.users import User, Role
from app.security import hash_password


USERNAME = "management@college.edu"
PASSWORD = "Admin@123"


def create_admin():

    # Ensure database tables exist.
    create_db_and_tables()

    with Session(engine) as session:

        # Check whether management account already exists.
        statement = select(User).where(
            User.username == USERNAME
        )

        existing_user = session.exec(statement).first()

        if existing_user:

            print("Management account already exists.")

            return

        # Create management user.
        admin = User(
            username=USERNAME,
            full_name="College Management",
            email=USERNAME,
            password_hash=hash_password(PASSWORD),
            role=Role.management,
            department_id=None,
            is_active=True,
            must_change_password=False
        )

        session.add(admin)

        session.commit()

        print("Management account created successfully!")

        print("Username:", USERNAME)
        print("Password:", PASSWORD)
        print("Role: management")


if __name__ == "__main__":
    create_admin()
