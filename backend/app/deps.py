from collections.abc import Iterator

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from .db import SessionLocal
from .errors import DomainError, Forbidden
from .models import User
from .security import read_token


class Unauthorized(DomainError):
    status_code = 401


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthorized("Sign in to continue.")
    user_id = read_token(authorization[7:])
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise Unauthorized("Your session has expired. Sign in again.")
    return user


def manager_only(user: User = Depends(current_user)) -> User:
    if not user.is_manager:
        raise Forbidden("Only managers can do this.")
    return user
