import secrets
import time
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    BROWSER_SESSION_SECONDS,
    REMEMBERED_SESSION_SECONDS,
    SESSION_COOKIE,
    digest_token,
    dummy_hash,
    password_hash,
)
from app.database.models import AuditLog, LoginSession, User


router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember: bool = False


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str


def database(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


def require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    expected_origin = f"{request.url.scheme}://{request.url.netloc}"
    if request.headers.get("sec-fetch-site") == "cross-site" or (
        origin is not None and origin != expected_origin
    ):
        raise HTTPException(403, "Request origin is not allowed.")


def current_user(request: Request, session: Session = Depends(database)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    login = session.get(LoginSession, digest_token(token)) if token else None
    if login is None or login.expires_at <= int(time.time()):
        raise HTTPException(401, "Please sign in.")
    user = session.get(User, login.user_id)
    if user is None:
        raise HTTPException(401, "Please sign in.")
    return user


@router.post("/login", response_model=UserResponse, dependencies=[Depends(require_same_origin)])
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(database),
):
    user = session.scalar(select(User).where(User.email == payload.email.casefold()))
    valid_password = password_hash.verify(payload.password, user.password_hash if user else dummy_hash)
    if user is None or not valid_password:
        raise HTTPException(401, "Email or password is incorrect.")

    now = int(time.time())
    lifetime = REMEMBERED_SESSION_SECONDS if payload.remember else BROWSER_SESSION_SECONDS
    previous_token = request.cookies.get(SESSION_COOKIE)
    if previous_token:
        previous = session.get(LoginSession, digest_token(previous_token))
        if previous:
            session.delete(previous)

    token = secrets.token_urlsafe(32)
    session.add(LoginSession(token_hash=digest_token(token), user_id=user.id, expires_at=now + lifetime))
    session.add(AuditLog(user_id=user.id, action="login", timestamp=now))
    session.commit()

    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=request.app.state.settings.cookie_secure,
        samesite="lax",
        max_age=lifetime if payload.remember else None,
    )
    return user


@router.post("/logout", status_code=204, dependencies=[Depends(require_same_origin)])
def logout(request: Request, response: Response, session: Session = Depends(database)):
    token = request.cookies.get(SESSION_COOKIE)
    login_session = session.get(LoginSession, digest_token(token)) if token else None
    if login_session:
        session.add(AuditLog(user_id=login_session.user_id, action="logout", timestamp=int(time.time())))
        session.delete(login_session)
        session.commit()
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=request.app.state.settings.cookie_secure, samesite="lax"
    )


@router.get("/me", response_model=UserResponse)
def me(response: Response, user: User = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return user
