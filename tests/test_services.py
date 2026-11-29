"""
Quick service tests using an in-memory SQLite database.

Run with:  python tests/test_services.py

The tests use plain asserts and a tiny `raises` helper, so they also work
under pytest without adding a dependency to the project.
"""

import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path

# Allow `python tests/test_services.py` from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, select

import app.models  # noqa: F401 - registers every table on SQLModel.metadata
from app.models.academics import (
    Department,
    MentorGroup,
    Section,
    Student,
)
from app.models.registration import Registration, RegistrationStatus
from app.models.users import Role, User
from app.services.approval import approve_registration
from app.services.placement import get_or_create_batch, pick_mentor_group, pick_section
from app.services.roll_number import next_roll_number


ADMISSION_YEAR = 2026


@contextmanager
def raises(expected_exception):
    try:
        yield
    except expected_exception:
        return
    raise AssertionError(
        f"Expected {expected_exception.__name__} to be raised."
    )


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    return Session(engine)


def make_department(session, code="CSE"):
    department = Department(
        code=code,
        name=f"{code} Department",
        intake=120,
    )
    session.add(department)
    session.flush()
    return department


def make_user(session, username, role, department=None, full_name=None):
    user = User(
        username=username,
        full_name=full_name or username,
        email=f"{username}@college.edu",
        password_hash="test-hash",
        role=role,
        department_id=department.id if department else None,
        is_active=True,
        must_change_password=False,
    )
    session.add(user)
    session.flush()
    return user


def make_mentor_group(session, section, name, mentor, capacity=30):
    group = MentorGroup(
        section_id=section.id,
        name=name,
        mentor_user_id=mentor.id,
        capacity=capacity,
    )
    session.add(group)
    session.flush()
    return group


def make_student(
    session,
    department,
    batch,
    section,
    group,
    roll,
    username,
):
    user = make_user(
        session,
        username,
        Role.student,
        department,
    )

    student = Student(
        user_id=user.id,
        roll_number=roll,
        full_name=user.full_name,
        dob=date(2008, 1, 15),
        gender="Female",
        phone="9999999999",
        email=user.email,
        parent_name="Test Parent",
        department_id=department.id,
        batch_id=batch.id,
        section_id=section.id,
        mentor_group_id=group.id if group else None,
        quota="General",
        admission_year=ADMISSION_YEAR,
    )
    session.add(student)
    session.flush()
    return student


def make_registration(session, department, reference_no, name, email):
    registration = Registration(
        reference_no=reference_no,
        full_name=name,
        dob=date(2008, 2, 10),
        gender="Female",
        phone="9876543210",
        email=email,
        parent_name="Test Parent",
        department_id=department.id,
        quota="General",
        entrance_rank=101,
        tenth_percent=88.5,
        inter_percent=91.2,
        photo_path="/static/photo.png",
        marks_memo_path="/static/marks.pdf",
        id_proof_path="/static/id.jpg",
        status=RegistrationStatus.pending,
    )
    session.add(registration)
    session.flush()
    return registration


def test_serials_go_001_002_003():
    with make_session() as session:
        department = make_department(session)

        assert next_roll_number(session, department, ADMISSION_YEAR) == (
            "26CSE001"
        )
        assert next_roll_number(session, department, ADMISSION_YEAR) == (
            "26CSE002"
        )
        assert next_roll_number(session, department, ADMISSION_YEAR) == (
            "26CSE003"
        )


def test_full_mentor_group_is_skipped():
    with make_session() as session:
        department = make_department(session)
        mentor_a = make_user(session, "mentor.a", Role.mentor, department)
        mentor_b = make_user(session, "mentor.b", Role.mentor, department)

        batch = get_or_create_batch(
            session,
            department,
            ADMISSION_YEAR,
        )
        section = pick_section(session, batch)

        full_group = make_mentor_group(
            session,
            section,
            "A",
            mentor_a,
        )
        spare_group = make_mentor_group(
            session,
            section,
            "B",
            mentor_b,
        )

        for index in range(30):
            make_student(
                session,
                department,
                batch,
                section,
                full_group,
                roll=f"26CSE{index:03d}",
                username=f"full.student{index}",
            )

        make_student(
            session,
            department,
            batch,
            section,
            spare_group,
            roll="26CSE900",
            username="spare.student",
        )

        picked = pick_mentor_group(session, section)

        assert picked is not None
        assert picked.id == spare_group.id

        # Fill the spare group too: no mentor group has space left.
        for index in range(29):
            make_student(
                session,
                department,
                batch,
                section,
                spare_group,
                roll=f"26TST{index:03d}",
                username=f"extra.student{index}",
            )

        assert pick_mentor_group(session, section) is None


def test_second_approve_fails():
    with make_session() as session:
        department = make_department(session)
        hod = make_user(
            session,
            "hod.cse@college.edu",
            Role.hod,
            department,
            full_name="CSE HOD",
        )
        mentor = make_user(
            session,
            "mentor.cse@college.edu",
            Role.mentor,
            department,
            full_name="CSE Mentor",
        )

        batch = get_or_create_batch(
            session,
            department,
            ADMISSION_YEAR,
        )
        section = pick_section(session, batch)
        make_mentor_group(session, section, "A", mentor)

        first = make_registration(
            session,
            department,
            "REG-2026-00001",
            "First Student",
            "first.student@example.com",
        )
        second = make_registration(
            session,
            department,
            "REG-2026-00002",
            "Second Student",
            "second.student@example.com",
        )

        # Approving two registrations in a row increases the roll number by 1.
        first_result = approve_registration(session, first, hod)
        second_result = approve_registration(session, second, hod)

        assert first_result["roll_number"] == "26CSE001"
        assert second_result["roll_number"] == "26CSE002"
        assert int(second_result["roll_number"][-3:]) - int(
            first_result["roll_number"][-3:]
        ) == 1
        assert len(first_result["temporary_password"]) == 8
        assert first_result["section_name"] == "A"
        assert first_result["mentor_group_name"] == "A"
        assert first_result["mentor_name"] == "CSE Mentor"
        assert first_result["warning"] is None

        students = session.exec(select(Student)).all()
        assert len(students) == 2

        # A second approval of the same registration must fail and must not
        # undo the two successful approvals.
        with raises(ValueError):
            approve_registration(session, first, hod)

        assert len(session.exec(select(Student)).all()) == 2


def test_approve_three_registrations_gives_001_002_003():
    with make_session() as session:
        department = make_department(session)
        hod = make_user(session, "hod.cse", Role.hod, department, "CSE HOD")
        mentor = make_user(session, "mentor.cse", Role.mentor, department, "Mentor")
        batch = get_or_create_batch(session, department, ADMISSION_YEAR)
        section = pick_section(session, batch)
        make_mentor_group(session, section, "A", mentor)

        regs = [
            make_registration(session, department, f"REG-2026-0000{i}", f"Student {i}", f"s{i}@example.com")
            for i in range(1, 4)
        ]

        results = [approve_registration(session, reg, hod) for reg in regs]
        assert [r["roll_number"] for r in results] == ["26CSE001", "26CSE002", "26CSE003"]


def test_hod_from_other_department_cannot_approve():
    with make_session() as session:
        cse = make_department(session, "CSE")
        ece = make_department(session, "ECE")
        ece_hod = make_user(session, "hod.ece", Role.hod, ece, "ECE HOD")
        registration = make_registration(session, cse, "REG-2026-00001", "Student", "s@example.com")

        with raises(ValueError):
            approve_registration(session, registration, ece_hod)

        assert registration.status == RegistrationStatus.pending
        assert registration.student_id is None
        assert len(session.exec(select(Student)).all()) == 0


def test_approval_without_mentor_group_returns_warning():
    with make_session() as session:
        department = make_department(session)
        hod = make_user(session, "hod.cse", Role.hod, department, "CSE HOD")
        # No mentor groups created for the section.
        registration = make_registration(session, department, "REG-2026-00001", "Student", "s@example.com")

        result = approve_registration(session, registration, hod)

        assert result["mentor_group_name"] is None
        assert result["mentor_name"] is None
        assert result["warning"] == "Create a new mentor group for this section"
        student = session.get(Student, result["student_id"])
        assert student is not None
        assert student.mentor_group_id is None


def test_approval_rolls_back_on_failure():
    with make_session() as session:
        department = make_department(session)
        hod = make_user(session, "hod.cse", Role.hod, department, "CSE HOD")
        mentor = make_user(session, "mentor.cse", Role.mentor, department, "Mentor")
        batch = get_or_create_batch(session, department, ADMISSION_YEAR)
        section = pick_section(session, batch)
        make_mentor_group(session, section, "A", mentor)

        # Pre-create conflicting username for the roll number that will be generated.
        conflict = User(
            username="26CSE001",
            full_name="Conflict",
            email="conflict@example.com",
            password_hash="hash",
            role=Role.student,
            department_id=department.id,
            is_active=True,
            must_change_password=False,
        )
        session.add(conflict)
        session.commit()

        registration = make_registration(session, department, "REG-2026-00001", "Student", "s@example.com")
        session.commit()
        registration_id = registration.id
        conflict_id = conflict.id

        with raises(ValueError):
            approve_registration(session, registration, hod)

        # After rollback the session is clean; re-query objects by id.
        registration = session.get(Registration, registration_id)
        assert registration is not None
        assert registration.status == RegistrationStatus.pending
        assert registration.student_id is None
        assert session.exec(select(Student)).all() == []
        # Counter increment should be rolled back; next approval gets 001.
        conflict = session.get(User, conflict_id)
        assert conflict is not None
        session.delete(conflict)
        session.commit()
        result = approve_registration(session, registration, hod)
        assert result["roll_number"] == "26CSE001"


if __name__ == "__main__":
    test_functions = [
        value
        for name, value in globals().items()
        if name.startswith("test_") and callable(value)
    ]

    for test_function in test_functions:
        test_function()
        print(f"PASS {test_function.__name__}")

    print(f"{len(test_functions)} service tests passed.")
