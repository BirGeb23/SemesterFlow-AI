import pytest
from pydantic import ValidationError

from app.main import create_app


@pytest.mark.parametrize(
    "env,origins",
    [
        ("test", '["*"]'),
        ("test", '["http://localhost:3000/path"]'),
        ("test", '["https://*.example.org"]'),
        ("production", '["http://localhost:3000"]'),
        ("invalid", '["http://localhost:3000"]'),
        ("development", "[]"),
    ],
)
def test_invalid_settings(
    monkeypatch: pytest.MonkeyPatch, env: str, origins: str
) -> None:
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", origins)
    with pytest.raises(ValidationError):
        create_app()
