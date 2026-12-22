import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole
from app.schemas.validation import NotNull


class UserPublic(BaseModel):
    """
    Full account details, including contact information. Despite the name, only
    return this to the user themselves, admins, or the organizer of an event
    they signed up for. For anyone else use UserProfile.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone_number: str | None = None
    role: UserRole
    is_active: bool
    dzongkhag: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    skills: str | None = None
    created_at: datetime


class UserProfile(BaseModel):
    """What other members may see: no contact details, role or account status."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    dzongkhag: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    skills: str | None = None
    created_at: datetime


class UserUpdate(BaseModel):
    """Fields a user may edit on their own profile (Module 2)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: Annotated[str | None, NotNull] = Field(default=None, min_length=2, max_length=150)
    phone_number: str | None = Field(default=None, max_length=20)
    dzongkhag: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)
    avatar_url: str | None = Field(default=None, max_length=500)
    skills: str | None = Field(default=None, max_length=500)


class AdminUserUpdate(UserUpdate):
    """Additional fields only an admin may change."""

    role: Annotated[UserRole | None, NotNull] = None
    is_active: Annotated[bool | None, NotNull] = None
