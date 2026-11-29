"""Verify the required content on each role dashboard."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.main import app
from app.database import engine
from app.models.users import User
from app.models.academics import Student


def get(client, username, password, path):
    client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    response = client.get(path)
    assert response.status_code == 200, response.text[:400]
    return response.text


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
        student_first_name = student.full_name.split(" ")[0]
        mentor_username = mentor.username
        trainer_username = trainer.username

    # Management dashboard.
    client = TestClient(app, follow_redirects=False)
    html = get(client, "management@college.edu", "Admin@123", "/management")
    for needle in [
        "Total students",
        "Students this year",
        "Departments",
        "Pending registrations",
        "Students per department",
        "Students per year",
        "/admin",
        "HOD",
    ]:
        assert needle in html, f"management missing: {needle}"
    assert "bar-chart-fill" in html
    print("management dashboard content: OK")

    # HOD dashboard.
    client = TestClient(app, follow_redirects=False)
    html = get(client, "hod.cse@college.edu", "Hod@123", "/hod")
    for needle in [
        "Students",
        "Sections",
        "Mentor groups",
        "Pending registrations",
        "All registrations",
        "Sections",
        "Mentors",
    ]:
        assert needle in html, f"hod missing: {needle}"
    assert "CSE" in html
    assert "ECE" not in html
    print("hod dashboard content: OK")

    # Mentor dashboard.
    client = TestClient(app, follow_redirects=False)
    html = get(client, mentor_username, "Mentor@123", "/mentor")
    for needle in [
        "Mentor group",
        "Students",
        "My students",
        "Mark attendance (Day 2)",
        "Roll number",
        "Phone",
    ]:
        assert needle in html, f"mentor missing: {needle}"
    print("mentor dashboard content: OK")

    # Trainer dashboard.
    client = TestClient(app, follow_redirects=False)
    html = get(client, trainer_username, "Trainer@123", "/trainer")
    for needle in [
        "Teaching assignments",
        "My teaching assignments",
        "Enter marks (Day 3)",
        "Subject",
        "Students",
    ]:
        assert needle in html, f"trainer missing: {needle}"
    print("trainer dashboard content: OK")

    # Student dashboard.
    client = TestClient(app, follow_redirects=False)
    html = get(client, student_username, "Student@123", "/student")
    for needle in [
        f"Welcome, {student_first_name}",
        "Roll number",
        "Year & semester",
        "Starts on Day 2",
        "Status",
        "My details",
        "Quota",
        "Parent name",
        "My mentor",
        "Mentor email",
        "Latest notice",
    ]:
        assert needle in html, f"student missing: {needle}"
    print("student dashboard content: OK")

    print("\nAll dashboard content checks passed.")


if __name__ == "__main__":
    main()
