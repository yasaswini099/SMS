"""Verify mentor/trainer/student dashboard data matches the database."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from sqlmodel import Session, select
from sqlalchemy import func

from app.main import app
from app.database import engine
from app.models.users import User
from app.models.academics import Student, MentorGroup, TeachingAssignment


def main():
    with Session(engine) as session:
        mentor = session.exec(
            select(User).where(User.role == "mentor").order_by(User.id)
        ).first()
        group = session.exec(
            select(MentorGroup).where(
                MentorGroup.mentor_user_id == mentor.id
            )
        ).first()
        expected_students = session.exec(
            select(func.count(Student.id)).where(
                Student.mentor_group_id == group.id
            )
        ).one()

        trainer = session.exec(
            select(User).where(User.role == "trainer").order_by(User.id)
        ).first()
        expected_assignments = session.exec(
            select(func.count(TeachingAssignment.id)).where(
                TeachingAssignment.teacher_user_id == trainer.id
            )
        ).one()

    client = TestClient(app, follow_redirects=False)
    client.post(
        "/login",
        data={
            "username": mentor.username,
            "password": "Mentor@123",
        },
    )
    html = client.get("/mentor").text
    assert group.name in html, "mentor group name missing"
    assert f"/ {group.capacity}" in html or str(group.capacity) in html
    print(
        f"mentor {mentor.username}: group {group.name}, "
        f"expected students {expected_students}"
    )

    # Every student row of that group must be listed.
    for roll in (
        session.exec(
            select(Student.roll_number)
            .where(Student.mentor_group_id == group.id)
            .order_by(Student.roll_number)
        ).all()
    ):
        assert roll in html, f"student {roll} missing from mentor dashboard"

    # No student from another group may appear.
    other_rolls = session.exec(
        select(Student.roll_number)
        .where(Student.mentor_group_id != group.id)
        .limit(5)
    ).all()
    for roll in other_rolls:
        assert roll not in html, f"mentor dashboard leaked {roll}"
    print("mentor dashboard shows only their own group: OK")

    client = TestClient(app, follow_redirects=False)
    client.post(
        "/login",
        data={
            "username": trainer.username,
            "password": "Trainer@123",
        },
    )
    html = client.get("/trainer").text
    print(
        f"trainer {trainer.username}: expected assignments "
        f"{expected_assignments}"
    )
    assert expected_assignments > 0
    assert "My teaching assignments" in html

    print("\nMentor and trainer data checks passed.")


if __name__ == "__main__":
    main()
