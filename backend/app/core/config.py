from typing import Literal

from pydantic import HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", hide_input_in_errors=True)
    app_env: Literal["development", "test", "production"] = "development"
    cors_allowed_origins: list[HttpUrl] = [HttpUrl("http://localhost:3000")]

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
            if self.app_env == "production" and url.scheme != "https":
                raise ValueError("Production requires explicit HTTPS origins")
        return self
