from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenType, read_token
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository


def get_user_repository(db: AsyncSession = Depends(get_db)) -> UserRepository:
    return UserRepository(db)


def get_auth_session_repository(db: AsyncSession = Depends(get_db)) -> AuthSessionRepository:
    return AuthSessionRepository(db)


async def get_current_user_optional(
    access_token_cookie: str | None = Cookie(default=None, alias="access_token"),
    authorization: str | None = Header(default=None),
    user_repo: UserRepository = Depends(get_user_repository),
    session_repo: AuthSessionRepository = Depends(get_auth_session_repository),
) -> User | None:
    """
    The logged-in user, or None without a valid session. Use it directly for
    endpoints that are public but behave differently for logged-in users (e.g.
    an events list that shows drafts to their organizer but not to visitors).

    Accepts the HttpOnly access-token cookie (normal browser flow) or a Bearer
    header (API clients/tests). The cookie wins since it's what the frontend uses.
    """
    token = access_token_cookie
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:]
    ids = read_token(token, TokenType.ACCESS)
    if not ids:
        return None
    user_id, session_id = ids
    if not await session_repo.is_active(session_id, user_id):
        return None
    user = await user_repo.get_by_id(user_id)
    return user if user and user.is_active else None


CurrentUserOptional = Annotated[User | None, Depends(get_current_user_optional)]


async def get_current_user(user: CurrentUserOptional) -> User:
    """Like get_current_user_optional, but responds 401 without a valid session."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: UserRole):
    """
    Dependency factory for role-based authorization, e.g.:
        @router.post(..., dependencies=[Depends(require_roles(UserRole.ADMIN))])
    """

    async def _check(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _check


require_admin = require_roles(UserRole.ADMIN)
require_organizer_or_admin = require_roles(UserRole.ORGANIZER, UserRole.ADMIN)
