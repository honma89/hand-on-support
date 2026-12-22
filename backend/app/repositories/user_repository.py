import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import UserRole
from app.models.user import User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.db.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def create(self, user: User) -> User:
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def list_page(
        self,
        q: str | None = None,
        role: UserRole | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[User], int]:
        """One page of matching users in name order, plus how many match in total."""
        query = select(User)
        if q:
            # autoescape: "_" is common in email addresses and must match literally.
            query = query.where(
                or_(
                    User.full_name.icontains(q, autoescape=True),
                    User.email.icontains(q, autoescape=True),
                )
            )
        if role:
            query = query.where(User.role == role)
        if is_active is not None:
            query = query.where(User.is_active.is_(is_active))

        total = await self.db.execute(select(func.count()).select_from(query.subquery()))
        page = await self.db.execute(
            query.order_by(func.lower(User.full_name), User.id).offset(offset).limit(limit)
        )
        return list(page.scalars().all()), int(total.scalar_one())

    async def save(self, user: User) -> User:
        await self.db.flush()
        await self.db.refresh(user)
        return user
