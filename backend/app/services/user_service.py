import uuid

from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import AdminUserUpdate, UserUpdate


class UserService:
    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    async def get_by_id_or_raise(self, user_id: uuid.UUID) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found.")
        return user

    async def update_own_profile(self, user: User, data: UserUpdate) -> User:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(user, field, value)
        return await self.user_repo.save(user)

    async def admin_update_user(self, user_id: uuid.UUID, data: AdminUserUpdate) -> User:
        user = await self.get_by_id_or_raise(user_id)
        stays_admin = data.role in (None, UserRole.ADMIN) and data.is_active is not False
        if not stays_admin and await self.user_repo.lock_active_admin_ids() == {user_id}:
            raise ConflictError("This is the only active admin. Make someone else an admin first.")
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(user, field, value)
        return await self.user_repo.save(user)

    async def list_users(
        self,
        offset: int,
        limit: int,
        q: str | None = None,
        role: UserRole | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[User], int]:
        return await self.user_repo.list_page(
            q=q, role=role, is_active=is_active, offset=offset, limit=limit
        )
