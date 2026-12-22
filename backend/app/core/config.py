import os
from typing import Literal

from pydantic import HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", hide_input_in_errors=True)
    app_env: Literal["development", "test", "production"] = "development"
    cors_allowed_origins: list[HttpUrl] = [HttpUrl("http://localhost:3000")]

    auth_mode: Literal["disabled", "emulator"] = "disabled"
    db_target: Literal["dev", "test", "e2e"] = "dev"

    @model_validator(mode="after")
    def check_mode(self) -> "Settings":
        emulator = os.environ.get("FIREBASE_AUTH_EMULATOR_HOST")
        if self.app_env == "production" and (
            emulator is not None or self.auth_mode != "disabled"
        ):
            raise ValueError("Local identity is forbidden in production")
        if self.auth_mode == "emulator":
            if (self.app_env == "test") != (self.db_target != "dev"):
                raise ValueError("Database does not match environment")
            if emulator != "127.0.0.1:9099":
                raise ValueError("Explicit loopback Auth emulator required")
        return self

    @model_validator(mode="after")
    def validate_origins(self) -> "Settings":
        if not self.cors_allowed_origins:
            raise ValueError("Set at least one explicit frontend origin")
        for url in self.cors_allowed_origins:
            if (
                url.username
                or url.password
                or url.query
                or url.fragment
                or url.path != "/"
                or "*" in (url.host or "")
            ):
                raise ValueError("Expected a plain origin without credentials or paths")
            if self.auth_mode == "emulator" and url.host not in {
                "localhost",
                "127.0.0.1",
                "[::1]",
            }:
                raise ValueError("Emulator origins must be loopback")
            if self.app_env == "production" and url.scheme != "https":
                raise ValueError("Production requires explicit HTTPS origins")
        return self
