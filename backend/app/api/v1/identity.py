import re
import secrets
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import AuthSession, User
from app.integrations.firebase import Identity, Rejected, Unavailable
from app.repositories.identity import owned_preferences
from app.schemas.identity import (
    Credentials,
    Input,
    PreferenceUpdate,
    PreferenceView,
    ProfileUpdate,
)
from app.services.sessions import LIFETIME, digest, issue, request_deletion, resolve

COOKIE = "sf_session"
CSRF = "sf_csrf"
CSRF_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")


class Confirmation(Input):
    confirmation: Literal["DELETE"]


def guard(request: Request) -> None:
    if request.method == "GET":
        return
    token = request.cookies.get(CSRF, "")
    if (
        request.headers.get("origin") not in request.app.state.origins
        or not CSRF_FORMAT.fullmatch(token)
        or not secrets.compare_digest(
            token.encode(), request.headers.get("x-csrf-token", "").encode()
        )
    ):
        raise HTTPException(403, "Refresh the page and try again.")


router = APIRouter(dependencies=[Depends(guard)])


def database(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as db:
        yield db
        db.commit()


DB = Annotated[Session, Depends(database, scope="function")]


def provider(request: Request) -> Identity:
    identity: Identity = request.app.state.provider
    return identity


def current(request: Request, db: DB) -> tuple[User, AuthSession]:
    return resolve(
        db, provider(request), request.cookies.get(COOKIE, ""), datetime.now(UTC)
    )


Principal = Annotated[tuple[User, AuthSession], Depends(current, scope="function")]


def cookie(response: Response, request: Request, name: str, value: str) -> None:
    response.set_cookie(
        name,
        value,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        max_age=int(LIFETIME.total_seconds()),
        path="/",
    )


@router.get("/auth/csrf")
def csrf(request: Request, response: Response) -> dict[str, str]:
    token = request.cookies.get(CSRF, "")
    if not CSRF_FORMAT.fullmatch(token):
        token = secrets.token_urlsafe(32)
    cookie(response, request, CSRF, token)
    return {"csrf": token}


def sign_in(
    data: Credentials, request: Request, response: Response, db: Session, register: bool
) -> None:
    request.app.state.limit.check()
    identity = provider(request)
    if register:
        # Avoid creating an emulator account when storage is unavailable.
        db.scalar(select(User.id).limit(0))
    uid = identity.exchange(data, register)
    token = issue(db, identity, uid, request.cookies.get(COOKIE, ""), datetime.now(UTC))
    cookie(response, request, COOKIE, token)
    cookie(response, request, CSRF, secrets.token_urlsafe(32))


@router.post("/auth/register", status_code=201)
def register(
    data: Credentials, request: Request, response: Response, db: DB
) -> dict[str, bool]:
    sign_in(data, request, response, db, True)
    return {"authenticated": True}


@router.post("/auth/login")
def login(
    data: Credentials, request: Request, response: Response, db: DB
) -> dict[str, bool]:
    sign_in(data, request, response, db, False)
    return {"authenticated": True}


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, db: DB) -> None:
    db.execute(
        delete(AuthSession).where(
            AuthSession.token_digest == digest(request.cookies.get(COOKIE, ""))
        )
    )
    response.delete_cookie(COOKIE)
    response.delete_cookie(CSRF)


@router.post("/auth/reauthenticate", status_code=204)
def reauthenticate(
    request: Request, data: Credentials, principal: Principal, db: DB
) -> None:
    request.app.state.limit.check()
    user, session = principal
    try:
        if provider(request).exchange(data, False) != user.firebase_uid:
            raise Rejected
    except (Rejected, Unavailable):
        # A failed attempt must not leave an earlier deletion grant usable.
        session.reauthenticated_at = None
        db.commit()
        raise
    session.reauthenticated_at = datetime.now(UTC)


@router.get("/me")
def profile(principal: Principal) -> dict[str, str]:
    user, _ = principal
    return {
        "id": str(user.id),
        "timezone": user.timezone,
        "account_status": user.account_status,
    }


@router.patch("/me")
def update_profile(data: ProfileUpdate, principal: Principal) -> dict[str, str]:
    user, _ = principal
    user.timezone = data.timezone
    user.planning_revision += 1
    return profile(principal)


@router.get("/me/preferences")
def preferences(principal: Principal, db: DB) -> PreferenceView:
    return PreferenceView.model_validate(
        owned_preferences(db, principal[0]), from_attributes=True
    )


@router.patch("/me/preferences")
def save_preferences(
    data: PreferenceUpdate, principal: Principal, db: DB
) -> PreferenceView:
    current_values = preferences(principal, db).model_dump()
    try:
        values = PreferenceView.model_validate(
            current_values | data.model_dump(exclude_unset=True)
        )
    except ValidationError:
        raise HTTPException(422, "Check the order of the session limits.") from None
    row = owned_preferences(db, principal[0])
    for key, value in values.model_dump().items():
        setattr(row, key, value)
    principal[0].planning_revision += 1
    return values


@router.delete("/me")
def remove(
    data: Confirmation, request: Request, principal: Principal, db: DB
) -> Response:
    from app.services.intake import discard

    discard(principal[0].id)
    complete = request_deletion(db, *principal, provider(request), datetime.now(UTC))
    response = Response(status_code=204 if complete else 202)
    response.delete_cookie(COOKIE)
    response.delete_cookie(CSRF)
    return response
