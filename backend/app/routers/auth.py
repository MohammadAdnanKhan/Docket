from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import Unauthorized, current_user, get_db
from ..models import User
from ..schemas import LoginIn, LoginOut, UserOut
from ..security import create_token, verify_password
from ..serializers import user_out

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/auth/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        # Same message either way, so the form doesn't reveal which emails have accounts.
        raise Unauthorized("That email and password don't match an account.")
    return LoginOut(token=create_token(user.id), user=user_out(user))


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [user_out(u) for u in db.scalars(select(User).order_by(User.name))]
