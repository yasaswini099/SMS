"""
Demo data seeder.

Run with:  python -m scripts.seed

The script always starts from a fresh, empty database: every table is dropped
and recreated, then the demo records are inserted. A fixed random seed means
every student in the class gets exactly the same data.

WARNING: the passwords used here are demo passwords only. Never use them for
real users or real data.
"""

import random
import sys
import warnings
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# Allow `python -m scripts.seed` from the project root.
BASE_DIR = Path(__file__).resolve().parent.parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from sqlalchemy.exc import SAWarning
from sqlmodel import Session, SQLModel, select

from app.config import settings
from app.database import engine, create_db_and_tables
from app.models import (
    Attendance,
    AttendanceStatus,
    Batch,
    Department,
    MentorGroup,
    Notice,
    NoticeAudience,
    Registration,
    RegistrationStatus,
    Role,
    Section,
    Student,
    StudentStatus,
    Subject,
    TeachingAssignment,
    User,
)
from app.security import hash_password
from app.services.roll_number import next_roll_number


# --------------------------------------------------
# DEMO CONSTANTS
# --------------------------------------------------

RANDOM_SEED = 20261126

MANAGEMENT_USERNAME = "management@college.edu"
MANAGEMENT_PASSWORD = "Admin@123"

HOD_PASSWORD = "Hod@123"
MENTOR_PASSWORD = "Mentor@123"
TRAINER_PASSWORD = "Trainer@123"
STUDENT_PASSWORD = "Student@123"

DEPARTMENTS = [
    ("CSE", "Computer Science and Engineering"),
    ("ECE", "Electronics and Communication Engineering"),
    ("EEE", "Electrical and Electronics Engineering"),
    ("MECH", "Mechanical Engineering"),
    ("CIVIL", "Civil Engineering"),
]

# Four admission years: the current admission year and the three before it.
ADMISSION_YEARS = [
    settings.ADMISSION_YEAR - 3,
    settings.ADMISSION_YEAR - 2,
    settings.ADMISSION_YEAR - 1,
    settings.ADMISSION_YEAR,
]

SECTION_NAMES = ["A", "B"]

# About 12-13 students per section: 40 sections x 12 = 480, plus 20 extra.
STUDENTS_PER_SECTION = 12
SECTIONS_WITH_EXTRA_STUDENT = 20

SUBJECTS_PER_DEPARTMENT_YEAR = 6

ATTENDANCE_PERIODS_PER_DAY = 6
ATTENDANCE_WORKING_DAYS = 6
ATTENDANCE_LATE_RATE = 0.08
ATTENDANCE_AT_RISK_RATE = 0.10

FIRST_NAMES = [
    "Aarav", "Vihaan", "Aditya", "Ananya", "Diya", "Ishaan", "Kabir",
    "Meera", "Neha", "Rohan", "Sanjana", "Arjun", "Priya", "Karthik",
    "Sneha", "Rahul", "Pooja", "Vikram", "Anjali", "Suresh", "Lakshmi",
    "Manoj", "Divya", "Ramesh", "Nisha", "Kiran", "Swathi", "Deepak",
    "Anitha", "Sreeja", "Harish", "Nandini", "Varun", "Meghana", "Ajay",
    "Kavya", "Sai", "Ritika", "Gaurav", "Shreya", "Nikhil", "Bhavana",
    "Venkat", "Ramya", "Tarun", "Chandrika", "Yash", "Preeti", "Suman",
]

LAST_NAMES = [
    "Sharma", "Verma", "Reddy", "Rao", "Patel", "Iyer", "Nair", "Menon",
    "Desai", "Kulkarni", "Joshi", "Mehta", "Shah", "Singh", "Kumar",
    "Gupta", "Choudhary", "Jain", "Mishra", "Pandey", "Ghosh", "Banerjee",
    "Mukherjee", "Pillai", "Krishnan", "Naidu", "Murthy", "Gowda", "Bhat",
    "Hegde", "Kamath", "Malhotra", "Kapoor", "Khanna", "Chowdary",
]

CITIES = [
    ("Hyderabad", "Telangana"),
    ("Bengaluru", "Karnataka"),
    ("Chennai", "Tamil Nadu"),
    ("Pune", "Maharashtra"),
    ("Mumbai", "Maharashtra"),
    ("New Delhi", "Delhi"),
    ("Kolkata", "West Bengal"),
    ("Warangal", "Telangana"),
    ("Vijayawada", "Andhra Pradesh"),
    ("Coimbatore", "Tamil Nadu"),
    ("Madurai", "Tamil Nadu"),
    ("Kochi", "Kerala"),
    ("Thiruvananthapuram", "Kerala"),
    ("Visakhapatnam", "Andhra Pradesh"),
    ("Bhubaneswar", "Odisha"),
    ("Indore", "Madhya Pradesh"),
    ("Jaipur", "Rajasthan"),
    ("Lucknow", "Uttar Pradesh"),
    ("Nagpur", "Maharashtra"),
    ("Mysuru", "Karnataka"),
    ("Mangaluru", "Karnataka"),
    ("Agra", "Uttar Pradesh"),
    ("Surat", "Gujarat"),
    ("Patna", "Bihar"),
]

QUOTAS = ["General", "BC-A", "BC-B", "SC", "ST", "EWS", "OBC"]

SUBJECTS = {
    "CSE": [
        ("Programming Fundamentals", "Computer Science and Engineering"),
        ("Data Structures", "Computer Science and Engineering"),
        ("Discrete Mathematics", "Computer Science and Engineering"),
        ("Computer Networks", "Computer Science and Engineering"),
        ("Operating Systems", "Computer Science and Engineering"),
        ("Database Management Systems", "Computer Science and Engineering"),
    ],
    "ECE": [
        ("Basic Electrical Engineering", "Electronics and Communication"),
        ("Analog Circuits", "Electronics and Communication"),
        ("Digital Signal Processing", "Electronics and Communication"),
        ("Microcontrollers", "Electronics and Communication"),
        ("Communication Systems", "Electronics and Communication"),
        ("VLSI Design", "Electronics and Communication"),
    ],
    "EEE": [
        ("Electrical Machines", "Electrical and Electronics"),
        ("Power System Analysis", "Electrical and Electronics"),
        ("Control Systems", "Electrical and Electronics"),
        ("High Voltage Engineering", "Electrical and Electronics"),
        ("Renewable Energy", "Electrical and Electronics"),
        ("Power Electronics", "Electrical and Electronics"),
    ],
    "MECH": [
        ("Engineering Thermodynamics", "Mechanical Engineering"),
        ("Fluid Mechanics", "Mechanical Engineering"),
        ("Machine Design", "Mechanical Engineering"),
        ("Manufacturing Processes", "Mechanical Engineering"),
        ("Heat Transfer", "Mechanical Engineering"),
        ("Automobile Engineering", "Mechanical Engineering"),
    ],
    "CIVIL": [
        ("Structural Analysis", "Civil Engineering"),
        ("Geotechnical Engineering", "Civil Engineering"),
        ("Transportation Engineering", "Civil Engineering"),
        ("Environmental Engineering", "Civil Engineering"),
        ("Concrete Technology", "Civil Engineering"),
        ("Surveying and Levelling", "Civil Engineering"),
    ],
}

NOTICES = [
    (
        "Semester examination schedule published",
        "The semester examination schedule for all branches has been "
        "published on the college notice board. Students must register for "
        "the examination fee before the last date mentioned in the schedule.",
        NoticeAudience.all,
    ),
    (
        "Internal assessment marks entry - Day 3",
        "External trainers will be able to enter internal assessment marks "
        "from the trainer dashboard once the marks module is released.",
        NoticeAudience.role,
    ),
    (
        "Library fine waiver",
        "All pending library fines are waived for the current semester. "
        "Students who still hold borrowed books should return them within "
        "two weeks.",
        NoticeAudience.all,
    ),
]


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def reset_database():
    """Drop every table and recreate an empty schema."""

    # The users <-> departments foreign keys form a cycle that SQLAlchemy
    # cannot sort for SQLite, so the tables are dropped one by one.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SAWarning)

        for table in reversed(SQLModel.metadata.sorted_tables):
            table.drop(engine, checkfirst=True)

    create_db_and_tables()


def build_password_hashes():
    """Hash each demo password once so seeding stays fast."""

    return {
        "management": hash_password(MANAGEMENT_PASSWORD),
        "hod": hash_password(HOD_PASSWORD),
        "mentor": hash_password(MENTOR_PASSWORD),
        "trainer": hash_password(TRAINER_PASSWORD),
        "student": hash_password(STUDENT_PASSWORD),
    }


def create_user(
    session,
    username,
    full_name,
    email,
    password_hash,
    role,
    department_id=None,
):
    user = User(
        username=username,
        full_name=full_name,
        email=email,
        password_hash=password_hash,
        role=role,
        department_id=department_id,
        is_active=True,
        must_change_password=False,
    )
    session.add(user)
    session.flush()
    return user


def random_person(rng):
    """Return a realistic Indian full name."""

    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def random_phone(rng):
    """Return an Indian mobile number in +91 98765 43210 style."""

    first = 7 + rng.randint(0, 2)
    digits = [first]
    for _ in range(4):
        digits.append(rng.randint(0, 9))
    middle = "".join(str(digit) for digit in digits)
    last = "".join(str(rng.randint(0, 9)) for _ in range(5))
    return f"+91 {middle} {last}"


def random_city(rng):
    city, state = rng.choice(CITIES)
    return f"{city}, {state}"


def current_semester_for(month):
    """Indian academic year runs June to May; odd semesters are odd months."""

    return 1 if month >= 6 else 2


def section_progress(admission_year, today):
    """Return (current_year, current_semester) for a batch.

    The academic year runs from June to May. Odd semesters (1, 3, 5, 7) run
    from June to December and even semesters (2, 4, 6, 8) from January to May.
    """

    year = today.year - admission_year + 1

    if year < 1:
        year = 1

    if year > 4:
        year = 4

    semester = (year - 1) * 2 + current_semester_for(today.month)

    if semester > 8:
        semester = 8

    return year, semester


def last_working_days(today, count):
    """Return the previous `count` working days, excluding Sundays and today."""

    days = []
    cursor = today - timedelta(days=1)

    while len(days) < count:
        # Monday-Saturday are working days; Sunday (weekday==6) is skipped.
        if cursor.weekday() != 6:
            days.append(cursor)
        cursor -= timedelta(days=1)

    days.reverse()
    return days


# --------------------------------------------------
# SEEDING
# --------------------------------------------------

def seed_demo_data():
    rng = random.Random(RANDOM_SEED)
    today = date.today()
    now = datetime.now(timezone.utc)

    reset_database()

    hashes = build_password_hashes()

    with Session(engine) as session:

        # ---------------- Management ----------------
        management = create_user(
            session,
            username=MANAGEMENT_USERNAME,
            full_name="College Management",
            email=MANAGEMENT_USERNAME,
            password_hash=hashes["management"],
            role=Role.management,
        )

        # ---------------- Departments and HODs ----------------
        departments = []

        for code, name in DEPARTMENTS:
            department = Department(
                code=code,
                name=name,
                intake=120,
            )
            session.add(department)
            session.flush()

            hod = create_user(
                session,
                username=f"hod.{code.lower()}@college.edu",
                full_name=f"{code} HOD",
                email=f"hod.{code.lower()}@college.edu",
                password_hash=hashes["hod"],
                role=Role.hod,
                department_id=department.id,
            )

            department.hod_user_id = hod.id
            session.add(department)
            session.flush()

            departments.append(department)

        # ---------------- Trainers ----------------
        trainers = []

        for index in range(1, 4):
            trainer = create_user(
                session,
                username=f"trainer{index}@college.edu",
                full_name=random_person(rng),
                email=f"trainer{index}@college.edu",
                password_hash=hashes["trainer"],
                role=Role.trainer,
            )
            trainers.append(trainer)

        # ---------------- Batches, sections, mentor groups ----------------
        section_rows = []
        total_sections = (
            len(departments) * len(ADMISSION_YEARS) * len(SECTION_NAMES)
        )
        sections_with_extra = set(
            rng.sample(range(total_sections), SECTIONS_WITH_EXTRA_STUDENT)
        )

        for department in departments:
            for admission_year in ADMISSION_YEARS:
                batch = Batch(
                    department_id=department.id,
                    start_year=admission_year,
                    end_year=admission_year + 4,
                )
                session.add(batch)
                session.flush()

                current_year, current_semester = section_progress(
                    admission_year,
                    today,
                )

                for section_name in SECTION_NAMES:
                    section = Section(
                        batch_id=batch.id,
                        name=section_name,
                        current_year=current_year,
                        current_semester=current_semester,
                        capacity=60,
                    )
                    session.add(section)
                    session.flush()

                    mentor = create_user(
                        session,
                        username=(
                            f"mentor.{department.code.lower()}."
                            f"{admission_year}{section_name.lower()}"
                            "@college.edu"
                        ),
                        full_name=random_person(rng),
                        email=(
                            f"mentor.{department.code.lower()}."
                            f"{admission_year}{section_name.lower()}"
                            "@college.edu"
                        ),
                        password_hash=hashes["mentor"],
                        role=Role.mentor,
                        department_id=department.id,
                    )

                    mentor_group = MentorGroup(
                        section_id=section.id,
                        name=(
                            f"{department.code}-{admission_year}-"
                            f"{section_name}"
                        ),
                        mentor_user_id=mentor.id,
                        capacity=30,
                    )
                    session.add(mentor_group)
                    session.flush()

                    section_rows.append(
                        {
                            "index": len(section_rows),
                            "department": department,
                            "batch": batch,
                            "section": section,
                            "mentor": mentor,
                            "mentor_group": mentor_group,
                            "admission_year": admission_year,
                        }
                    )

        # ---------------- Students ----------------
        first_roll = None
        students_by_section = {}

        for row in section_rows:
            department = row["department"]
            section = row["section"]
            mentor_group = row["mentor_group"]
            admission_year = row["admission_year"]
            students_by_section.setdefault(section.id, [])

            count = STUDENTS_PER_SECTION

            if row["index"] in sections_with_extra:
                count += 1

            for _ in range(count):
                full_name = random_person(rng)

                # The same roll number rule used by real approvals keeps the
                # counters correct, so the next real approval gets the next
                # serial number.
                roll_number = next_roll_number(
                    session,
                    department,
                    admission_year,
                )

                if first_roll is None:
                    first_roll = roll_number

                student_user = create_user(
                    session,
                    username=roll_number,
                    full_name=full_name,
                    email=f"{roll_number.lower()}@student.gist.edu",
                    password_hash=hashes["student"],
                    role=Role.student,
                    department_id=department.id,
                )

                birth_year = admission_year - 18
                status = StudentStatus.active

                if rng.random() < 0.02:
                    status = StudentStatus.detained

                student = Student(
                    user_id=student_user.id,
                    roll_number=roll_number,
                    full_name=full_name,
                    dob=date(
                        birth_year,
                        rng.randint(1, 12),
                        rng.randint(1, 28),
                    ),
                    gender=rng.choice(["Male", "Female"]),
                    phone=random_phone(rng),
                    email=f"{roll_number.lower()}@student.gist.edu",
                    parent_name=f"{rng.choice(LAST_NAMES)} {rng.choice(['Sr.', 'Jr.'])}",
                    department_id=department.id,
                    batch_id=row["batch"].id,
                    section_id=section.id,
                    mentor_group_id=mentor_group.id,
                    quota=rng.choice(QUOTAS),
                    admission_year=admission_year,
                    status=status,
                    created_at=now - timedelta(days=rng.randint(30, 900)),
                )
                session.add(student)
                session.flush()
                students_by_section[section.id].append(student)

        # ---------------- Subjects and teaching assignments ----------------
        trainer_index = 0

        for department in departments:
            for admission_year in ADMISSION_YEARS:
                level = admission_year - settings.ADMISSION_YEAR + 4

                matching = [
                    row
                    for row in section_rows
                    if row["department"].id == department.id
                    and row["admission_year"] == admission_year
                ]

                for subject_index, (subject_name, branch_name) in enumerate(
                    SUBJECTS[department.code]
                ):
                    code = f"{department.code}{level}{subject_index + 1:02d}"

                    subject = Subject(
                        code=code,
                        name=subject_name,
                        department_id=department.id,
                        year=level,
                        semester=subject_index + 1,
                        credits=4 if subject_index % 2 == 0 else 3,
                    )
                    session.add(subject)
                    session.flush()

                    target = matching[subject_index % len(matching)]

                    if level == 4:
                        teacher = trainers[
                            trainer_index % len(trainers)
                        ]
                        trainer_index += 1
                    else:
                        teacher = target["mentor"]

                    assignment = TeachingAssignment(
                        subject_id=subject.id,
                        section_id=target["section"].id,
                        teacher_user_id=teacher.id,
                    )
                    session.add(assignment)
                    session.flush()

        # ---------------- Registrations ----------------
        registration_number = 1

        for department in departments:
            statuses = (
                [RegistrationStatus.pending] * 6
                + [RegistrationStatus.correction]
                + [RegistrationStatus.rejected]
            )

            for status in statuses:
                full_name = random_person(rng)
                city = random_city(rng)

                registration = Registration(
                    reference_no=(
                        f"REG-{settings.ADMISSION_YEAR}-"
                        f"{registration_number:05d}"
                    ),
                    full_name=full_name,
                    dob=date(
                        settings.ADMISSION_YEAR - 18,
                        rng.randint(1, 12),
                        rng.randint(1, 28),
                    ),
                    gender=rng.choice(["Male", "Female"]),
                    phone=random_phone(rng),
                    email=(
                        f"{full_name.split()[0].lower()}."
                        f"{full_name.split()[1].lower()}"
                        f"{registration_number}@gmail.com"
                    ),
                    parent_name=(
                        f"{rng.choice(LAST_NAMES)} "
                        f"{rng.choice(['Sr.', 'Jr.'])}"
                    ),
                    department_id=department.id,
                    quota=rng.choice(QUOTAS),
                    entrance_rank=rng.randint(1, 5000),
                    tenth_percent=round(rng.uniform(60, 98), 2),
                    inter_percent=round(rng.uniform(65, 99), 2),
                    photo_path="",
                    marks_memo_path="",
                    id_proof_path="",
                    status=status,
                    hod_remarks=(
                        "Please re-upload a clearer marks memo."
                        if status == RegistrationStatus.correction
                        else (
                            "Marks memo could not be verified."
                            if status == RegistrationStatus.rejected
                            else None
                        )
                    ),
                    submitted_at=now - timedelta(
                        days=rng.randint(1, 60),
                        hours=rng.randint(0, 23),
                    ),
                )
                session.add(registration)
                registration_number += 1

        # ---------------- Attendance history ----------------
        attendance_days = last_working_days(today, ATTENDANCE_WORKING_DAYS)
        total_periods = ATTENDANCE_WORKING_DAYS * ATTENDANCE_PERIODS_PER_DAY
        attendance_records = []

        for row in section_rows:
            section = row["section"]
            mentor = row["mentor"]
            section_students = students_by_section.get(section.id, [])

            if not section_students:
                continue

            student_absences = {}
            for student in section_students:
                bucket = rng.random()
                if bucket < ATTENDANCE_AT_RISK_RATE:
                    # ~10% at-risk: below 75% => absent for more than 9 of 36 periods.
                    absences = rng.randint(10, 18)
                elif bucket < 0.95:
                    # ~85% target band: 80-95% => absent for 2 to 7 of 36 periods.
                    absences = rng.randint(2, 7)
                else:
                    # ~5% remaining: keep valid percentages (75-100%).
                    absences = rng.choice([0, 1, 8, 9])
                student_absences[student.id] = absences

            for student in section_students:
                absence_count = student_absences[student.id]
                absent_slots = set(rng.sample(range(total_periods), absence_count))

                # Mark a small number of present records as Late, leaving every
                # student with at least some Present records and valid percentage.
                present_slots = [i for i in range(total_periods) if i not in absent_slots]
                late_count = min(len(present_slots), max(1, int(len(present_slots) * ATTENDANCE_LATE_RATE)))
                late_slots = set(rng.sample(present_slots, late_count))

                for slot_index in range(total_periods):
                    day_index = slot_index // ATTENDANCE_PERIODS_PER_DAY
                    period = (slot_index % ATTENDANCE_PERIODS_PER_DAY) + 1
                    attendance_date = attendance_days[day_index]

                    if slot_index in absent_slots:
                        status = AttendanceStatus.absent
                    elif slot_index in late_slots:
                        status = AttendanceStatus.late
                    else:
                        status = AttendanceStatus.present

                    attendance_records.append(
                        Attendance(
                            student_id=student.id,
                            section_id=section.id,
                            date=attendance_date,
                            period=period,
                            status=status,
                            marked_by_user_id=mentor.id,
                        )
                    )

        session.add_all(attendance_records)

        # ---------------- Notices ----------------
        for title, body, audience in NOTICES:
            notice = Notice(
                title=title,
                body=body,
                audience=audience,
                department_id=None,
                section_id=None,
                role=(
                    Role.trainer
                    if audience == NoticeAudience.role
                    else None
                ),
                created_by_user_id=management.id,
                created_at=now - timedelta(days=rng.randint(1, 20)),
            )
            session.add(notice)

        session.commit()

        summary = print_summary(session, first_roll)

    return summary


# --------------------------------------------------
# SUMMARY
# --------------------------------------------------

def print_summary(session, first_roll):
    """Print one demo login per role and the record counts."""

    tables = [
        ("users", User),
        ("departments", Department),
        ("batches", Batch),
        ("sections", Section),
        ("mentor_groups", MentorGroup),
        ("students", Student),
        ("subjects", Subject),
        ("teaching_assignments", TeachingAssignment),
        ("registrations", Registration),
        ("notices", Notice),
        ("attendance", Attendance),
    ]

    counts = []

    for label, model in tables:
        count = len(session.exec(select(model)).all())
        counts.append((label, count))

    at_risk_count = 0
    for student in session.exec(select(Student)).all():
        records = session.exec(
            select(Attendance).where(Attendance.student_id == student.id)
        ).all()
        if not records:
            continue
        present = sum(1 for r in records if r.status != AttendanceStatus.absent)
        percentage = (present / len(records)) * 100
        if percentage < 75:
            at_risk_count += 1

    print("")
    print("=" * 66)
    print("GIST SMS - DEMO DATA READY")
    print("=" * 66)
    print("")
    print("Demo logins (DEMO PASSWORDS ONLY - never use them for real users)")
    print("-" * 66)
    print(f"Management    {MANAGEMENT_USERNAME} / {MANAGEMENT_PASSWORD}")
    print("HOD           hod.cse@college.edu / " + HOD_PASSWORD)
    print(
        "Mentor        mentor.cse.2026a@college.edu / " + MENTOR_PASSWORD
    )
    print("Trainer       trainer1@college.edu / " + TRAINER_PASSWORD)
    print(f"Student       {first_roll} / {STUDENT_PASSWORD}")
    print("")
    print("Records in each table")
    print("-" * 66)

    for label, count in counts:
        print(f"{label:<24}{count}")

    print("-" * 66)
    print(f"{'students_below_75%':<24}{at_risk_count}")
    print("-" * 66)
    print("Start the app with: uvicorn app.main:app --reload")
    print("=" * 66)

    return counts


if __name__ == "__main__":
    seed_demo_data()
