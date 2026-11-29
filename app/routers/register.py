
import re
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import (
    APIRouter,
    Request,
    Depends,
    Form,
    File,
    UploadFile
)
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from sqlalchemy import func

from app.database import get_session
from app.models import (
    Department,
    Registration,
    RegistrationStatus,
    Student
)


router = APIRouter(tags=["Public Registration"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)

UPLOAD_DIR = BASE_DIR / "static" / "uploads" / "registrations"

MAX_FILE_SIZE = 2 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".pdf"
}


# --------------------------------------------------
# COMMON HELPERS
# --------------------------------------------------

def get_departments(session):

    return session.exec(
        select(Department).order_by(Department.name)
    ).all()


def render_registration_form(
    request,
    session,
    error=None,
    registration=None,
    form_data=None
):

    return templates.TemplateResponse(
        request=request,
        name="register/form.html",
        context={
            "title": "Student Registration",
            "card_class": "registration-card",
            "departments": get_departments(session),
            "error": error,
            "registration": registration,
            "form_data": form_data or {},
            "editing": registration is not None
        }
    )


def get_status_value(status):

    return status.value if hasattr(status, "value") else status


def calculate_age(dob):

    today = date.today()

    try:
        cutoff = today.replace(year=today.year - 16)
    except ValueError:
        cutoff = today.replace(
            year=today.year - 16,
            day=28
        )

    return dob <= cutoff


def validate_percentage(value, field_name):

    try:
        percentage = float(value)
    except (ValueError, TypeError):
        raise ValueError(
            f"{field_name} must be a valid number."
        )

    if not 0 <= percentage <= 100:
        raise ValueError(
            f"{field_name} must be between 0 and 100."
        )

    return percentage


def validate_details(
    full_name,
    dob,
    gender,
    phone,
    email,
    parent_name,
    department_id,
    quota,
    entrance_rank,
    tenth_percent,
    inter_percent,
    session
):

    if not all([
        full_name.strip(),
        dob,
        gender.strip(),
        phone.strip(),
        email.strip(),
        parent_name.strip(),
        department_id,
        quota.strip(),
        tenth_percent,
        inter_percent
    ]):
        raise ValueError("Please fill in all required fields.")

    if not re.fullmatch(r"[0-9]{10}", phone.strip()):
        raise ValueError(
            "Phone number must contain exactly 10 digits."
        )

    try:
        dob_value = date.fromisoformat(dob)
    except ValueError:
        raise ValueError("Please enter a valid date of birth.")

    if dob_value > date.today():
        raise ValueError("Date of birth cannot be in the future.")

    if not calculate_age(dob_value):
        raise ValueError(
            "Student must be at least 16 years old."
        )

    try:
        department_id_value = int(department_id)
    except (ValueError, TypeError):
        raise ValueError("Please select a valid branch.")

    department = session.get(
        Department,
        department_id_value
    )

    if not department:
        raise ValueError("Selected branch does not exist.")

    tenth = validate_percentage(
        tenth_percent,
        "10th percentage"
    )

    intermediate = validate_percentage(
        inter_percent,
        "Intermediate percentage"
    )

    if entrance_rank.strip():
        try:
            rank = int(entrance_rank)
            if rank <= 0:
                raise ValueError
        except ValueError:
            raise ValueError(
                "Entrance rank must be a positive whole number."
            )
    else:
        rank = None

    return {
        "full_name": full_name.strip(),
        "dob": dob_value,
        "gender": gender.strip(),
        "phone": phone.strip(),
        "email": email.strip(),
        "parent_name": parent_name.strip(),
        "department_id": department_id_value,
        "quota": quota.strip(),
        "entrance_rank": rank,
        "tenth_percent": tenth,
        "inter_percent": intermediate
    }


async def read_upload(upload, required=True):

    if upload is None or not upload.filename:

        if required:
            raise ValueError("Please upload all three documents.")

        return None

    extension = Path(upload.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Invalid file format for {upload.filename}. "
            "Allowed formats: JPG, JPEG, PNG and PDF."
        )

    content = await upload.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise ValueError(
            f"{upload.filename} exceeds the 2 MB limit. "
            "Please upload a smaller file."
        )

    if not content:
        raise ValueError(
            f"{upload.filename} is empty."
        )

    return {
        "extension": extension,
        "content": content
    }


def save_uploads(reference_no, files):

    folder = UPLOAD_DIR / reference_no

    folder.mkdir(parents=True, exist_ok=True)

    saved = {}

    try:

        for field_name, file_data in files.items():

            if file_data is None:
                continue

            filename = field_name + file_data["extension"]

            file_path = folder / filename

            file_path.write_bytes(file_data["content"])

            saved[field_name] = (
                f"/static/uploads/registrations/"
                f"{reference_no}/{filename}"
            )

        return saved

    except Exception:

        import shutil
        shutil.rmtree(folder, ignore_errors=True)

        raise


def remove_upload_folder(reference_no):

    import shutil
    shutil.rmtree(UPLOAD_DIR / reference_no, ignore_errors=True)


def remove_replaced_uploads(registration, files, saved_paths):

    prefix = (
        f"/static/uploads/registrations/"
        f"{registration.reference_no}/"
    )

    for field, file_data in files.items():

        if file_data is None:
            continue

        old_path = getattr(registration, f"{field}_path", None)

        if not old_path or old_path == saved_paths.get(field):
            continue

        if not old_path.startswith(prefix):
            continue

        old_file = BASE_DIR / old_path.lstrip("/")

        if old_file.is_file():
            old_file.unlink()


def generate_reference_no(session):

    highest_id = session.exec(
        select(func.max(Registration.id))
    ).one()

    next_number = (highest_id or 0) + 1

    year = datetime.now().year

    return f"REG-{year}-{next_number:05d}"


# --------------------------------------------------
# GET /register
# PUBLIC REGISTRATION FORM
# --------------------------------------------------

@router.get("/register")
def registration_page(
    request: Request,
    session: Session = Depends(get_session)
):

    return render_registration_form(
        request,
        session
    )


# --------------------------------------------------
# POST /register
# SUBMIT NEW REGISTRATION
# --------------------------------------------------

@router.post("/register")
async def submit_registration(
    request: Request,

    full_name: str = Form(...),
    dob: str = Form(...),
    gender: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    parent_name: str = Form(...),

    department_id: str = Form(...),
    quota: str = Form(...),
    entrance_rank: str = Form(""),

    tenth_percent: str = Form(...),
    inter_percent: str = Form(...),

    photo: UploadFile | None = File(default=None),
    marks_memo: UploadFile | None = File(default=None),
    id_proof: UploadFile | None = File(default=None),

    session: Session = Depends(get_session)
):

    form_data = {
        "full_name": full_name,
        "dob": dob,
        "gender": gender,
        "phone": phone,
        "email": email,
        "parent_name": parent_name,
        "department_id": department_id,
        "quota": quota,
        "entrance_rank": entrance_rank,
        "tenth_percent": tenth_percent,
        "inter_percent": inter_percent
    }

    saved_reference = None

    try:

        data = validate_details(
            full_name,
            dob,
            gender,
            phone,
            email,
            parent_name,
            department_id,
            quota,
            entrance_rank,
            tenth_percent,
            inter_percent,
            session
        )

        files = {
            "photo": await read_upload(photo),
            "marks_memo": await read_upload(marks_memo),
            "id_proof": await read_upload(id_proof)
        }

        reference_no = generate_reference_no(session)
        saved_reference = reference_no

        saved_paths = save_uploads(
            reference_no,
            files
        )

        registration = Registration(
            reference_no=reference_no,
            **data,
            photo_path=saved_paths["photo"],
            marks_memo_path=saved_paths["marks_memo"],
            id_proof_path=saved_paths["id_proof"],
            status=RegistrationStatus.pending,
            submitted_at=datetime.now(timezone.utc)
        )

        session.add(registration)
        session.commit()

        return RedirectResponse(
            url=f"/register/done/{reference_no}",
            status_code=303
        )

    except ValueError as error:

        session.rollback()

        if saved_reference:
            remove_upload_folder(saved_reference)

        return render_registration_form(
            request,
            session,
            error=str(error),
            form_data=form_data
        )

    except Exception:

        session.rollback()

        if saved_reference:
            remove_upload_folder(saved_reference)

        import logging
        logging.exception("Registration submission failed")

        return render_registration_form(
            request,
            session,
            error="Unable to submit registration. Please try again.",
            form_data=form_data
        )


# --------------------------------------------------
# GET /register/done/{reference_no}
# SUCCESS PAGE
# --------------------------------------------------

@router.get("/register/done/{reference_no}")
def registration_done(
    reference_no: str,
    request: Request
):

    return templates.TemplateResponse(
        request=request,
        name="register/done.html",
        context={
            "title": "Registration Successful",
            "card_class": "registration-card",
            "reference_no": reference_no
        }
    )


# --------------------------------------------------
# GET /register/status
# TRACKING PAGE
# --------------------------------------------------

@router.get("/register/status")
def registration_status_page(
    request: Request
):

    return templates.TemplateResponse(
        request=request,
        name="register/status.html",
        context={
            "title": "Track Application",
            "card_class": "registration-card",
            "registration": None,
            "error": None
        }
    )


# --------------------------------------------------
# POST /register/status
# FIND APPLICATION
# --------------------------------------------------

@router.post("/register/status")
def check_registration_status(
    request: Request,
    reference_no: str = Form(...),
    session: Session = Depends(get_session)
):

    registration = session.exec(
        select(Registration).where(
            Registration.reference_no == reference_no.strip()
        )
    ).first()

    if not registration:

        return templates.TemplateResponse(
            request=request,
            name="register/status.html",
            context={
                "title": "Track Application",
                "card_class": "registration-card",
                "registration": None,
                "reference_no": reference_no.strip(),
                "error": "No application found with this reference number."
            }
        )

    department = session.get(
        Department,
        registration.department_id
    )

    student = None

    if registration.student_id:
        student = session.get(
            Student,
            registration.student_id
        )

    return templates.TemplateResponse(
        request=request,
        name="register/status.html",
        context={
            "title": "Application Status",
            "card_class": "registration-card",
            "registration": registration,
            "reference_no": reference_no.strip(),
            "department": department,
            "student": student,
            "status_value": get_status_value(registration.status),
            "error": None
        }
    )


# --------------------------------------------------
# GET /register/edit/{reference_no}
# EDIT CORRECTION APPLICATION
# --------------------------------------------------

@router.get("/register/edit/{reference_no}")
def edit_registration_page(
    reference_no: str,
    request: Request,
    session: Session = Depends(get_session)
):

    registration = session.exec(
        select(Registration).where(
            Registration.reference_no == reference_no
        )
    ).first()

    if not registration:
        return RedirectResponse(
            url="/register/status",
            status_code=303
        )

    if get_status_value(registration.status) != "correction":
        return RedirectResponse(
            url="/register/status",
            status_code=303
        )

    return render_registration_form(
        request,
        session,
        registration=registration
    )


# --------------------------------------------------
# POST /register/edit/{reference_no}
# RESUBMIT CORRECTED APPLICATION
# --------------------------------------------------

@router.post("/register/edit/{reference_no}")
async def update_registration(
    reference_no: str,
    request: Request,

    full_name: str = Form(...),
    dob: str = Form(...),
    gender: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    parent_name: str = Form(...),

    department_id: str = Form(...),
    quota: str = Form(...),
    entrance_rank: str = Form(""),

    tenth_percent: str = Form(...),
    inter_percent: str = Form(...),

    photo: UploadFile | None = File(default=None),
    marks_memo: UploadFile | None = File(default=None),
    id_proof: UploadFile | None = File(default=None),

    session: Session = Depends(get_session)
):

    form_data = {
        "full_name": full_name,
        "dob": dob,
        "gender": gender,
        "phone": phone,
        "email": email,
        "parent_name": parent_name,
        "department_id": department_id,
        "quota": quota,
        "entrance_rank": entrance_rank,
        "tenth_percent": tenth_percent,
        "inter_percent": inter_percent
    }

    registration = session.exec(
        select(Registration).where(
            Registration.reference_no == reference_no
        )
    ).first()

    if (
        not registration
        or get_status_value(registration.status) != "correction"
    ):
        return RedirectResponse(
            url="/register/status",
            status_code=303
        )

    try:

        data = validate_details(
            full_name,
            dob,
            gender,
            phone,
            email,
            parent_name,
            department_id,
            quota,
            entrance_rank,
            tenth_percent,
            inter_percent,
            session
        )

        files = {
            "photo": await read_upload(photo, required=False),
            "marks_memo": await read_upload(
                marks_memo,
                required=False
            ),
            "id_proof": await read_upload(
                id_proof,
                required=False
            )
        }

        saved_paths = save_uploads(
            reference_no,
            files
        )

        remove_replaced_uploads(registration, files, saved_paths)

        for field, value in data.items():
            setattr(registration, field, value)

        for field, path in saved_paths.items():
            setattr(registration, field + "_path", path)

        registration.status = RegistrationStatus.pending
        registration.hod_remarks = None
        registration.decided_at = None
        registration.decided_by_user_id = None
        registration.submitted_at = datetime.now(timezone.utc)

        session.add(registration)
        session.commit()

        return RedirectResponse(
            url=f"/register/done/{reference_no}",
            status_code=303
        )

    except ValueError as error:

        session.rollback()

        return render_registration_form(
            request,
            session,
            error=str(error),
            registration=registration,
            form_data=form_data
        )

    except Exception:

        session.rollback()

        import logging
        logging.exception("Registration correction failed")

        return render_registration_form(
            request,
            session,
            error="Unable to resubmit application. Please try again.",
            registration=registration,
            form_data=form_data
        )
