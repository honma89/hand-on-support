import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import BadgeCriteriaType
from app.schemas.validation import MAX_INT


class BadgeCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    icon: str = Field(default="🏅", min_length=1, max_length=10)
    criteria_type: BadgeCriteriaType
    criteria_value: int = Field(ge=1, le=MAX_INT)


class BadgeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    icon: str
    criteria_type: BadgeCriteriaType
    criteria_value: int


class UserBadgeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    badge_id: uuid.UUID
    awarded_at: datetime
    badge: BadgeResponse
