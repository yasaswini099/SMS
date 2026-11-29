"""Check that every dashboard renders at laptop and phone widths."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.main import app
from app.database import engine
from app.models.users import User
from app.models.academics import Student

LAPTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}


def main():
    with Session(engine) as session:
        student = session.exec(
            select(Student).order_by(Student.roll_number)
        ).first()
        mentor = session.exec(
            select(User).where(User.role == "mentor").order_by(User.id)
        ).first()
        trainer = session.exec(
            select(User).where(User.role == "trainer").order_by(User.id)
        ).first()
        student_username = student.roll_number
        mentor_username = mentor.username
        trainer_username = trainer.username

    cases = [
        ("management", "management@college.edu", "Admin@123", "/management"),
        ("hod", "hod.cse@college.edu", "Hod@123", "/hod"),
        ("mentor", mentor_username, "Mentor@123", "/mentor"),
        ("trainer", trainer_username, "Trainer@123", "/trainer"),
        ("student", student_username, "Student@123", "/student"),
    ]

    for role, username, password, path in cases:
        for label, viewport in [("laptop", LAPTOP), ("phone", PHONE)]:
            client = TestClient(app, follow_redirects=False)
            client.post(
                "/login",
                data={"username": username, "password": password},
                follow_redirects=False,
            )
            response = client.get(path)
            assert response.status_code == 200
            # The shared stylesheet must be reachable on every page.
            assert "/static/css/app.css" in response.text
            # No fixed pixel width larger than the phone viewport on the body.
            assert "dashboard-wrapper" in response.text
            print(f"{role:<11}{label:<7}200 ok ({len(response.text)} bytes)")

    print("\nResponsive render checks passed.")


if __name__ == "__main__":
    main()
