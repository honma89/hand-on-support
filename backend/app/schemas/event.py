import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.models.enums import EventStatus
from app.schemas.validation import MAX_INT, ImageUrl, NotNull


# The most points one event can award, so nobody can hand out unlimited points.
# The event form has the same limit: MAX_EVENT_POINTS in lib/constants/bhutan.ts.
MAX_EVENT_POINTS = 100


class EventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1)
    category: str = Field(min_length=1, max_length=100)
    dzongkhag: str = Field(min_length=1, max_length=100)
    location_detail: str | None = Field(default=None, max_length=300)
    start_datetime: AwareDatetime
    end_datetime: AwareDatetime
    capacity: int | None = Field(default=None, ge=1, le=MAX_INT)
    points_reward: int = Field(default=10, ge=0, le=MAX_EVENT_POINTS)
    status: Literal[EventStatus.DRAFT, EventStatus.PUBLISHED] = EventStatus.DRAFT
    image_url: ImageUrl = Field(default=None, max_length=500)
    location_id: uuid.UUID | None = None


class EventUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Annotated[str | None, NotNull] = Field(default=None, min_length=3, max_length=200)
    description: Annotated[str | None, NotNull] = Field(default=None, min_length=1)
    category: Annotated[str | None, NotNull] = Field(default=None, min_length=1, max_length=100)
    dzongkhag: Annotated[str | None, NotNull] = Field(default=None, min_length=1, max_length=100)
    location_detail: str | None = Field(default=None, max_length=300)
    start_datetime: Annotated[AwareDatetime | None, NotNull] = None
    end_datetime: Annotated[AwareDatetime | None, NotNull] = None
    capacity: int | None = Field(default=None, ge=1, le=MAX_INT)
    points_reward: Annotated[int | None, NotNull] = Field(default=None, ge=0, le=MAX_EVENT_POINTS)
    status: Annotated[EventStatus | None, NotNull] = None
    image_url: ImageUrl = Field(default=None, max_length=500)
    location_id: uuid.UUID | None = None


class EventPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    category: str
    dzongkhag: str
    location_detail: str | None
    start_datetime: datetime
    end_datetime: datetime
    capacity: int | None
    points_reward: int
    status: EventStatus
    image_url: str | None
    organizer_id: uuid.UUID
    created_at: datetime


class EventDetail(EventPublic):
    registered_count: int
    spots_remaining: int | None
