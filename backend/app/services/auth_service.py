import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    TooManyAttemptsError,
    UnauthorizedError,
    ValidationError,
)
from app.core.security import (
    TokenType,
    create_access_token,
    create_refresh_token,
    hash_password,
    read_token,
    verify_password,
)
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.login_attempt_repository import LoginAttemptRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest

settings = get_settings()


def _session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        session_repo: AuthSessionRepository,
        attempt_repo: LoginAttemptRepository,
    ):
        self.user_repo = user_repo
        self.session_repo = session_repo
        self.attempt_repo = attempt_repo

    async def register(self, data: RegisterRequest) -> User:
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise ConflictError("An account with this email already exists.")

        user = User(
            email=data.email.lower(),
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            phone_number=data.phone_number,
            role=UserRole.VOLUNTEER,
        )
        return await self.user_repo.create(user)

    async def _claim_attempt(self, email: str) -> None:
        """Counts a password guess; raises once there have been too many."""
        window = timedelta(minutes=settings.LOGIN_WINDOW_MINUTES)
        if not await self.attempt_repo.claim(email, settings.LOGIN_MAX_ATTEMPTS, window):
            raise TooManyAttemptsError(
                "Too many wrong passwords for this email. "
                f"Please try again in {settings.LOGIN_WINDOW_MINUTES} minutes."
            )

    async def change_password(
        self, user: User, current: str, new: str, keep_session_id: uuid.UUID | None
    ) -> None:
        """Changes the password and logs out the user's other devices."""
        # Limited like logins, so a borrowed session can't be used to guess it.
        await self._claim_attempt(user.email)
        if not verify_password(current, user.hashed_password):
            raise ValidationError("Your current password isn't right.")
        await self.attempt_repo.clear(user.email)
        if new == current:
            raise ValidationError("Choose a password that's different from your current one.")
        user.hashed_password = hash_password(new)
        await self.session_repo.end_others(user.id, keep=keep_session_id)

    async def authenticate(self, email: str, password: str) -> User:
        await self._claim_attempt(email)
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password.")
        await self.attempt_repo.clear(email)
        if not user.is_active:
            raise UnauthorizedError("This account has been deactivated.")
        return user

    async def start_session(self, user: User) -> tuple[str, str]:
        """Records a new login. Returns (access_token, refresh_token)."""
        session = await self.session_repo.create(user.id, _session_expiry())
        return self._issue_tokens(user, str(session.id))

    async def renew_session(self, refresh_token: str | None) -> tuple[User, str, str]:
        """Returns (user, access_token, refresh_token) for a session that's still open."""
        ids = read_token(refresh_token, TokenType.REFRESH)
        if ids:
            user_id, session_id = ids
            user = await self.user_repo.get_by_id(user_id)
            if (
                user
                and user.is_active
                and await self.session_repo.is_active(session_id, user_id)
                and await self.session_repo.extend(session_id, _session_expiry())
            ):
                return user, *self._issue_tokens(user, str(session_id))
        raise UnauthorizedError("Invalid or expired refresh token.")

    async def end_session(self, refresh_token: str | None, access_token: str | None) -> None:
        """Ends the session either token belongs to, on the server too."""
        ids = read_token(refresh_token, TokenType.REFRESH) or read_token(
            access_token, TokenType.ACCESS
        )
        if ids:
            await self.session_repo.end(ids[1])

    @staticmethod
    def _issue_tokens(user: User, session_id: str) -> tuple[str, str]:
        user_id = str(user.id)
        return (
            create_access_token(user_id=user_id, role=user.role.value, session_id=session_id),
            create_refresh_token(user_id=user_id, session_id=session_id),
        )
