import uuid
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.login_attempt import LoginAttempt


class LoginAttemptRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def claim(self, email: str, limit: int, window: timedelta) -> bool:
        """
        Records a login attempt. False if the email has used up its attempts.

        Commits before counting so that simultaneous guesses see each other;
        otherwise a burst of them could all slip under the limit. A refused
        attempt isn't kept, so retrying doesn't make the wait longer.
        """
        email = email.lower()
        cutoff = func.now() - window
        # SKIP LOCKED: someone else is already deleting those rows.
        expired = (
            select(LoginAttempt.id)
            .where(LoginAttempt.attempted_at <= cutoff)
            .with_for_update(skip_locked=True)
        )
        await self.db.execute(delete(LoginAttempt).where(LoginAttempt.id.in_(expired)))
        attempt_id = uuid.uuid4()
        self.db.add(LoginAttempt(id=attempt_id, email=email))
        await self.db.commit()

        used = await self.db.execute(
            select(func.count())
            .select_from(LoginAttempt)
            .where(LoginAttempt.email == email, LoginAttempt.attempted_at > cutoff)
        )
        if used.scalar_one() <= limit:
            return True
        await self.db.execute(delete(LoginAttempt).where(LoginAttempt.id == attempt_id))
        await self.db.commit()
        return False

    async def clear(self, email: str) -> None:
        await self.db.execute(delete(LoginAttempt).where(LoginAttempt.email == email.lower()))
