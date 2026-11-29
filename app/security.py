
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


# Hash a password using bcrypt.
def hash_password(password: str) -> str:

    password_bytes = password.encode("utf-8")

    salt = bcrypt.gensalt()

    hashed = bcrypt.hashpw(password_bytes, salt)

    return hashed.decode("utf-8")


# Verify a password against its stored hash.
def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )

    except (ValueError, TypeError):
        return False


# Create a JWT access token.
def create_access_token(user_id: int, role) -> str:

    if hasattr(role, "value"):
        role = role.value

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire
    }

    token = jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm="HS256"
    )

    return token


# Decode and validate a JWT token.
def decode_access_token(token: str):

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=["HS256"]
        )

        user_id = payload.get("sub")
        role = payload.get("role")

        if not user_id or not role:
            return None

        return payload

    except jwt.InvalidTokenError:
        return None
