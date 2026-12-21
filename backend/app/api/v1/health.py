from fastapi import APIRouter

from app.schemas.health import Health

router = APIRouter()


@router.get("/health")
def health() -> Health:
    """Process liveness only. No student data or external calls."""
    return Health()
