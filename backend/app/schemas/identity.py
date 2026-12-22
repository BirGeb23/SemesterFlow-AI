from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Credentials(Input):
    email: str = Field(pattern=r"^[a-zA-Z0-9.+_-]{1,64}@example\.test$")
    password: SecretStr = Field(min_length=12, max_length=128)


class ProfileUpdate(Input):
    timezone: str = Field(max_length=64)

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError("Unknown time zone") from e
        return value


Minutes = Annotated[int, Field(ge=1, le=1440)]


class PreferenceUpdate(Input):
    daily_limit_minutes: Minutes | None = None
    preferred_session_minutes: Minutes | None = None
    minimum_session_minutes: Minutes | None = None
    maximum_session_minutes: Minutes | None = None
    break_minutes: Minutes | None = None

    @model_validator(mode="after")
    def provided(self) -> "PreferenceUpdate":
        if (
            not self.model_fields_set
            or None in self.model_dump(exclude_unset=True).values()
        ):
            raise ValueError("Supply at least one value")
        return self


class PreferenceView(Input):
    daily_limit_minutes: Minutes
    preferred_session_minutes: Minutes
    minimum_session_minutes: Minutes
    maximum_session_minutes: Minutes
    break_minutes: Minutes

    @model_validator(mode="after")
    def ordered(self) -> "PreferenceView":
        if (
            not self.minimum_session_minutes
            <= self.preferred_session_minutes
            <= self.maximum_session_minutes
            <= self.daily_limit_minutes
        ):
            raise ValueError("Inconsistent durations")
        return self
