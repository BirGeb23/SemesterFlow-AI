"""Look up only the verified provider identity or the authenticated owner's row."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Preferences, User


def lock_identity(db: Session, verified_uid: str) -> User | None:
    return db.scalar(
        select(User).where(User.firebase_uid == verified_uid).with_for_update()
    )


def owned_preferences(db: Session, owner: User) -> Preferences:
    return db.get_one(Preferences, owner.id)
