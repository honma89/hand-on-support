from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    TooManyAttemptsError,
    UnauthorizedError,
    ValidationError,
)
from app.core.security import TokenType, read_token
from app.db.session import get_db
from app.deps import CurrentUser
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.login_attempt_repository import LoginAttemptRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import ChangePasswordRequest, LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserPublic
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()

ACCESS_COOKIE_NAME = "access_token"
REFRESH_COOKIE_NAME = "refresh_token"


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    is_prod = settings.APP_ENV == "production"
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=is_prod,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=is_prod,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        # Scoped to the refresh endpoint only — the browser never needs to
        # send this cookie anywhere else, minimizing exposure.
        path="/api/v1/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")


def _too_many_attempts(e: TooManyAttemptsError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=e.message,
        headers={"Retry-After": str(settings.LOGIN_WINDOW_MINUTES * 60)},
    )


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db), AuthSessionRepository(db), LoginAttemptRepository(db))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
):
    try:
        user = await service.register(data)
    except ConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=e.message)
    access_token, refresh_token = await service.start_session(user)
    await db.commit()

    _set_auth_cookies(response, access_token, refresh_token)
    return TokenResponse(access_token=access_token, user=UserPublic.model_validate(user))


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
):
    try:
        user = await service.authenticate(data.email, data.password)
    except UnauthorizedError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=e.message)
    except TooManyAttemptsError as e:
        raise _too_many_attempts(e)
    access_token, refresh_token = await service.start_session(user)
    await db.commit()

    _set_auth_cookies(response, access_token, refresh_token)
    return TokenResponse(access_token=access_token, user=UserPublic.model_validate(user))


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
):
    """
    Mints a new access token (and extends the session) from a valid refresh
    cookie. This is what lets the frontend keep a user logged in silently
    after the short-lived access token expires.
    """
    try:
        user, access_token, new_refresh_token = await service.renew_session(refresh_token)
    except UnauthorizedError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=e.message)
    await db.commit()

    _set_auth_cookies(response, access_token, new_refresh_token)
    return TokenResponse(access_token=access_token, user=UserPublic.model_validate(user))


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    data: ChangePasswordRequest,
    current_user: CurrentUser,
    access_token: str | None = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
):
    """Logs out every other device, and this one stays logged in."""
    ids = read_token(access_token, TokenType.ACCESS)
    try:
        await service.change_password(
            current_user,
            data.current_password,
            data.new_password,
            keep_session_id=ids[1] if ids else None,
        )
    except ValidationError as e:
        # Not 401: the frontend takes that to mean the session is over.
        await db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.message)
    except TooManyAttemptsError as e:
        raise _too_many_attempts(e)
    await db.commit()


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    access_token: str | None = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
):
    await service.end_session(refresh_token, access_token)
    await db.commit()
    _clear_auth_cookies(response)


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: CurrentUser):
    return current_user
