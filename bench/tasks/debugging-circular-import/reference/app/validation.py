from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import User


def validate_email(email: str) -> str:
    email = email.strip()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise ValueError(f"invalid email: {email!r}")
    return email.lower()


def validate_user(user: User) -> bool:
    return validate_email(user.email) == user.email
