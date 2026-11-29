
from pathlib import Path

from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models.users import User
from app.security import (
    verify_password,
    hash_password,
    create_access_token
)
from app.deps import get_current_user


router = APIRouter(tags=["Authentication"])

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)


def get_dashboard_url(role):

    role = role.value if hasattr(role, "value") else role

    dashboards = {
        "management": "/management",
        "hod": "/hod",
        "mentor": "/mentor",
        "trainer": "/trainer",
        "student": "/student"
    }

    return dashboards.get(role, "/login")


@router.get("/login")
def login_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "title": "Login",
            "card_class": "login-card",
            "error": None
        }
    )


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    session: Session = Depends(get_session)
):

    statement = select(User).where(
        User.username == username.strip()
    )

    user = session.exec(statement).first()

    if (
        not user
        or not verify_password(password, user.password_hash)
        or not user.is_active
    ):

        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "title": "Login",
                "card_class": "login-card",
                "error": "Wrong username or password"
            },
            status_code=401
        )

    token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    if user.must_change_password:
        redirect_url = "/change-password"
    else:
        redirect_url = get_dashboard_url(user.role)

    response = RedirectResponse(
        url=redirect_url,
        status_code=303
    )

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=60 * settings.ACCESS_TOKEN_MINUTES,
        secure=False
    )

    return response


@router.get("/change-password")
def change_password_page(
    request: Request,
    user: User = Depends(get_current_user)
):

    return templates.TemplateResponse(
        request=request,
        name="change_password.html",
        context={
            "title": "Change Password",
            "user": user,
            "error": None
        }
    )


@router.post("/change-password")
def change_password(
    request: Request,
    new_password: str = Form(...),
    confirm_password: str = Form(...),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):

    if new_password != confirm_password:

        return templates.TemplateResponse(
            request=request,
            name="change_password.html",
            context={
                "title": "Change Password",
                "user": user,
                "error": "Passwords do not match."
            },
            status_code=400
        )

    if len(new_password) < 8:

        return templates.TemplateResponse(
            request=request,
            name="change_password.html",
            context={
                "title": "Change Password",
                "user": user,
                "error": "Password must contain at least 8 characters."
            },
            status_code=400
        )

    db_user = session.get(User, user.id)

    if not db_user or not db_user.is_active:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    db_user.password_hash = hash_password(new_password)
    db_user.must_change_password = False

    session.add(db_user)
    session.commit()

    return RedirectResponse(
        url=get_dashboard_url(db_user.role),
        status_code=303
    )


@router.get("/logout")
def logout():

    response = RedirectResponse(
        url="/login",
        status_code=303
    )

    response.delete_cookie(
        key="access_token",
        httponly=True,
        samesite="lax"
    )

    return response
