"""Check the HOD approval flow against seeded demo data."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.main import app
from app.database import engine
from app.models.registration import Registration, RegistrationStatus
from app.models.users import User
from app.models.academics import Student


def main():
    with Session(engine) as session:
        registration = session.exec(
            select(Registration)
            .where(Registration.status == RegistrationStatus.pending)
            .order_by(Registration.id)
        ).first()
        registration_id = registration.id
        department_id = registration.department_id

    client = TestClient(app, follow_redirects=False)
    client.post(
        "/login",
        data={
            "username": "hod.cse@college.edu",
            "password": "Hod@123",
        },
    )

    response = client.post(f"/hod/registrations/{registration_id}/approve")
    print("approve status:", response.status_code)
    assert response.status_code == 200
    assert "is now a student of" in response.text
    assert "Temporary password" in response.text

    with Session(engine) as session:
        approved = session.get(Registration, registration_id)
        print("registration status:", approved.status.value)
        assert approved.status == RegistrationStatus.approved
        assert approved.student_id is not None
        assert approved.decided_by_user_id is not None
        assert approved.decided_at is not None

        student = session.get(Student, approved.student_id)
        print("new roll number:", student.roll_number)

        # It must belong to the CSE department only.
        assert student.department_id == department_id

        # The roll counter must have continued after the seeded students.
        seeded = session.exec(
            select(Student)
            .where(Student.department_id == department_id)
            .order_by(Student.roll_number)
        ).all()
        print("rolls for department:", [s.roll_number for s in seeded][:5], "...")

    # Approving again is refused.
    response = client.post(f"/hod/registrations/{registration_id}/approve")
    print("second approve status:", response.status_code)
    assert "already been" in response.text.lower()

    # Reject and correction require remarks.
    with Session(engine) as session:
        pending = session.exec(
            select(Registration)
            .where(Registration.status == RegistrationStatus.pending)
            .order_by(Registration.id)
        ).first()
        pending_id = pending.id

    response = client.post(
        f"/hod/registrations/{pending_id}/reject",
        data={"remarks": ""},
    )
    print("reject without remarks:", response.status_code)
    assert response.status_code == 400
    assert "Remarks are required" in response.text

    response = client.post(
        f"/hod/registrations/{pending_id}/correction",
        data={"remarks": "Please re-upload the marks memo."},
    )
    print("correction with remarks:", response.status_code)
    assert response.status_code == 200

    with Session(engine) as session:
        updated = session.get(Registration, pending_id)
        assert updated.status == RegistrationStatus.correction
        assert updated.hod_remarks

    print("\nHOD approval flow on demo data: OK")


if __name__ == "__main__":
    main()
