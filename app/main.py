
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.admin import setup_admin
from app.config import settings
from app.database import create_db_and_tables
from app.routers.auth import get_dashboard_url
from app.routers.auth import router as auth_router
from app.routers.hod import router as hod_router
from app.routers.management import router as management_router
from app.routers.mentor import router as mentor_router
from app.routers.register import router as register_router
from app.routers.student import router as student_router
from app.routers.trainer import router as trainer_router
from app.security import decode_access_token


BASE_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)


# Application startup and shutdown.
@asynccontextmanager
async def lifespan(app: FastAPI):

    create_db_and_tables()

    yield


# Create FastAPI application.
app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan
)


# Mount static files.
app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)


# Register authentication router.
app.include_router(auth_router)

# Register public registration router.
app.include_router(register_router)

# Register HOD approval router.
app.include_router(hod_router)

# Register Management dashboard router.
app.include_router(management_router)

# Register mentor, trainer and student dashboards.
app.include_router(mentor_router)
app.include_router(trainer_router)
app.include_router(student_router)

# SQLAdmin for Management.
setup_admin(app)


# Friendly 403 error page.
@app.exception_handler(HTTPException)
async def http_exception_handler(
    request: Request,
    exc: HTTPException
):

    if exc.status_code == 403:

        # Send the visitor back to the dashboard of their own role.
        home_url = "/login"

        token = request.cookies.get("access_token")
        payload = decode_access_token(token) if token else None

        if payload:
            home_url = get_dashboard_url(payload.get("role"))

        return templates.TemplateResponse(
            request=request,
            name="403.html",
            context={
                "title": "Not Allowed",
                "detail": exc.detail,
                "home_url": home_url,
            },
            status_code=403
        )

    # Redirects and other HTTP errors retain FastAPI behavior.
    from fastapi.exception_handlers import (
        http_exception_handler as default_http_exception_handler
    )

    return await default_http_exception_handler(
        request,
        exc
    )


# Health check.
@app.get("/health")
def health_check():

    return {"status": "ok"}


# Homepage redirect.
@app.get("/")
def home():

    from fastapi.responses import RedirectResponse

    return RedirectResponse(
        url="/login",
        status_code=303
    )
