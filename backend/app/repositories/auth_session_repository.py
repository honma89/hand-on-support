import uuid
from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_session import AuthSession


class AuthSessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_id: uuid.UUID, expires_at: datetime) -> AuthSession:
        # Tidy up the user's old logins while we're here.
        await self.db.execute(
            delete(AuthSession).where(
                AuthSession.user_id == user_id, AuthSession.expires_at <= func.now()
            )
        )
        session = AuthSession(user_id=user_id, expires_at=expires_at)
        self.db.add(session)
        await self.db.flush()
        return session

    async def is_active(self, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            select(AuthSession.id).where(
                AuthSession.id == session_id,
                AuthSession.user_id == user_id,
                AuthSession.expires_at > func.now(),
            )
        )
        return result.scalar_one_or_none() is not None

    async def extend(self, session_id: uuid.UUID, expires_at: datetime) -> bool:
        """False if the session ended in the meantime, e.g. by logging out."""
        result = await self.db.execute(
            update(AuthSession)
            .where(AuthSession.id == session_id)
            .values(expires_at=expires_at)
            .returning(AuthSession.id)
        )
        return result.scalar_one_or_none() is not None

    async def end_others(self, user_id: uuid.UUID, keep: uuid.UUID | None) -> None:
        """Ends all of a user's sessions, except the one to keep if there is one."""
        query = delete(AuthSession).where(AuthSession.user_id == user_id)
        if keep:
            query = query.where(AuthSession.id != keep)
        await self.db.execute(query)

    async def end(self, session_id: uuid.UUID) -> None:
        await self.db.execute(delete(AuthSession).where(AuthSession.id == session_id))
