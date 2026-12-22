"""Loopback-only synthetic identity adapter. No live Firebase project."""

import os
from time import time
from typing import Protocol
from uuid import uuid4

import firebase_admin
import httpx
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from pydantic import BaseModel, Field, SecretStr

from app.schemas.identity import Credentials

HOST = "127.0.0.1:9099"
PROJECT = "demo-semesterflow"


class Rejected(Exception):
    pass


class Unavailable(Exception):
    pass


class Identity(Protocol):
    def exchange(self, data: Credentials, register: bool) -> str: ...
    def active(self, uid: str, issued: float) -> bool: ...
    def delete(self, uid: str) -> None: ...


class Evidence(BaseModel):
    local_id: str = Field(alias="localId", min_length=1, max_length=128)
    token: SecretStr = Field(alias="idToken", min_length=1)


class Emulator:
    def __init__(self) -> None:
        if os.getenv("FIREBASE_AUTH_EMULATOR_HOST") != HOST:
            raise RuntimeError("Only the local Firebase emulator is permitted")
        self.app = firebase_admin.initialize_app(
            options={"projectId": PROJECT, "httpTimeout": 5}, name=uuid4().hex
        )
        self.client = auth.Client(self.app)

    def close(self) -> None:
        firebase_admin.delete_app(self.app)

    def exchange(self, data: Credentials, register: bool) -> str:
        action = "signUp" if register else "signInWithPassword"
        try:
            res = httpx.post(
                f"http://{HOST}/identitytoolkit.googleapis.com/v1/accounts:{action}",
                params={"key": PROJECT},
                json={
                    "email": data.email,
                    "password": data.password.get_secret_value(),
                    "returnSecureToken": True,
                },
                timeout=5,
                trust_env=False,
            )
            if res.status_code == 400:
                raise Rejected
            res.raise_for_status()
            evidence = Evidence.model_validate_json(res.content)
            claims = self.client.verify_id_token(
                evidence.token.get_secret_value(), check_revoked=True
            )
            uid = evidence.local_id
            if (
                claims.get("uid") != uid
                or not isinstance(claims.get("exp"), int)
                or claims["exp"] <= time()
                or not isinstance(claims.get("email"), str)
                or claims.get("aud") != PROJECT
                or claims.get("email", "").lower() != data.email.lower()
            ):
                raise Rejected
            return uid
        except (
            auth.InvalidIdTokenError,
            auth.UserDisabledError,
            auth.UserNotFoundError,
        ):
            raise Rejected from None
        except (httpx.HTTPError, FirebaseError, ValueError, KeyError, TypeError):
            raise Unavailable from None

    def active(self, uid: str, issued: float) -> bool:
        try:
            user = self.client.get_user(uid)
            return bool(
                not user.disabled
                and (user.tokens_valid_after_timestamp or 0) <= issued * 1000
            )
        except auth.UserNotFoundError:
            return False
        except (FirebaseError, ValueError):
            raise Unavailable from None

    def delete(self, uid: str) -> None:
        try:
            self.client.delete_user(uid)
        except auth.UserNotFoundError:
            return
        except (FirebaseError, ValueError):
            raise Unavailable from None
