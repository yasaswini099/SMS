"""Smoke check for the five role dashboards against the seeded database."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app
from app.database import engine
from sqlmodel import Session, select
from app.models.users import User
from app.models.academics import Student, MentorGroup
from app.models.registration import Registration, RegistrationStatus
from sqlalchemy import func


def login(client, username, password):
    response = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    return response.status_code


def main():
    with Session(engine) as session:
        student = session.exec(
            select(Student).order_by(Student.roll_number)
        ).first()
        mentor = session.exec(
            select(User).where(User.role == "mentor")
        ).first()
        trainer = session.exec(
            select(User).where(User.role == "trainer")
        ).first()
        student_username = student.roll_number
        mentor_username = mentor.username
        trainer_username = trainer.username

        counts = {
            "students": session.exec(
                select(func.count(Student.id))
            ).one(),
            "registrations": session.exec(
                select(func.count(Registration.id))
            ).one(),
            "max_group": session.exec(
                select(func.count(Student.id))
                .where(Student.mentor_group_id.is_not(None))
                .group_by(Student.mentor_group_id)
            ).all(),
        }

        pending_per_dept = {}
        for row in session.exec(
            select(Registration.department_id, func.count(Registration.id))
            .where(Registration.status == RegistrationStatus.pending)
            .group_by(Registration.department_id)
        ).all():
            pending_per_dept[row[0]] = row[1]

    print("students:", counts["students"])
    print("registrations:", counts["registrations"])
    print("max students in a mentor group:", max(counts["max_group"]))
    print("pending per department:", pending_per_dept)

    checks = [
        ("management", "management@college.edu", "Admin@123", "/management"),
        ("hod", "hod.cse@college.edu", "Hod@123", "/hod"),
        ("mentor", mentor_username, "Mentor@123", "/mentor"),
        ("trainer", trainer_username, "Trainer@123", "/trainer"),
        ("student", student_username, "Student@123", "/student"),
    ]

    for role, username, password, dashboard in checks:
        client = TestClient(app, follow_redirects=False)
        status = login(client, username, password)
        response = client.get(dashboard)
        print(
            f"{role:<12} login={status} dashboard={response.status_code} "
            f"len={len(response.text)}"
        )
        assert response.status_code == 200, response.text[:400]

    # Cross-role access must show the friendly not-allowed page.
    client = TestClient(app, follow_redirects=False)
    login(client, student_username, "Student@123")

    for dashboard in ["/management", "/hod", "/mentor", "/trainer"]:
        response = client.get(dashboard)
        ok = response.status_code == 403 and "Not allowed" in response.text
        print(f"student -> {dashboard:<14} {response.status_code} friendly={ok}")
        assert ok, response.text[:400]

    # HOD sees only its own department.
    client = TestClient(app, follow_redirects=False)
    login(client, "hod.cse@college.edu", "Hod@123")
    response = client.get("/hod")
    assert "CSE" in response.text
    assert "ECE" not in response.text, "HOD dashboard leaked another department"
    print("hod dashboard shows only its own department: OK")

    # Registration list for the HOD is department scoped.
    response = client.get("/hod/registrations")
    assert response.status_code == 200
    print("hod registrations page:", response.status_code)

    print("\nAll dashboard smoke checks passed.")


if __name__ == "__main__":
    main()
