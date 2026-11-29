
from fastapi import Request, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.models.users import User
from app.security import decode_access_token


# Get the currently logged-in user.
def get_current_user(
    request: Request,
    session: Session = Depends(get_session)
):

    # Read JWT token from HTTP-only cookie.
    token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=303,
            headers={"Location": "/login"}
        )

    # Decode the token.
    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=303,
            headers={"Location": "/login"}
        )

    # Get user ID from JWT.
    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=303,
            headers={"Location": "/login"}
        )

    # Load user from database.
    user = session.get(User, user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=303,
            headers={"Location": "/login"}
        )

    # Confirm token role still matches the database role.
    token_role = payload.get("role")
    actual_role = (
        user.role.value
        if hasattr(user.role, "value")
        else user.role
    )

    if token_role != actual_role:
        raise HTTPException(
            status_code=303,
            headers={"Location": "/login"}
        )

    return user


# Role-based access dependency factory.
def require_role(*roles):

    def role_checker(
        user: User = Depends(get_current_user)
    ):

        allowed_roles = [
            role.value if hasattr(role, "value") else role
            for role in roles
        ]

        user_role = (
            user.role.value
            if hasattr(user.role, "value")
            else user.role
        )

        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to access this page."
            )

        return user

    return role_checker
