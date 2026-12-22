import uuid
from datetime import datetime, timedelta, timezone

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.enums import EventStatus, NotificationType, RegistrationStatus, UserRole
from app.models.event import Event
from app.models.user import User
from app.repositories.address_repository import AddressRepository
from app.repositories.event_repository import EventRepository
from app.repositories.registration_repository import RegistrationRepository
from app.schemas.event import EventCreate, EventDetail, EventPublic, EventUpdate
from app.services.notification_service import NotificationService
from app.services.waitlist_service import WaitlistService

# Bhutan has one time zone and no daylight saving.
BHUTAN_TIME = timezone(timedelta(hours=6))


def _time_and_place(event: Event) -> tuple[datetime, datetime, str, str | None]:
    return event.start_datetime, event.end_datetime, event.dzongkhag, event.location_detail


class EventService:
    def __init__(
        self,
        event_repo: EventRepository,
        registration_repo: RegistrationRepository,
        notification_service: NotificationService,
        address_repo: AddressRepository | None = None,
    ):
        self.event_repo = event_repo
        self.registration_repo = registration_repo
        self.notification_service = notification_service
        self.address_repo = address_repo
        self.waitlist = WaitlistService(event_repo, registration_repo, notification_service)

    @staticmethod
    def _assert_can_manage(event: Event, actor: User) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if actor.role == UserRole.ORGANIZER and event.organizer_id == actor.id:
            return
        raise ForbiddenError("You do not have permission to manage this event.")

    @staticmethod
    def _assert_can_change_status(event: Event, old: EventStatus) -> None:
        if event.status == EventStatus.COMPLETED:
            if old != EventStatus.PUBLISHED:
                raise ConflictError("Only a published event can be marked as completed.")
            if event.start_datetime > datetime.now(timezone.utc):
                raise ConflictError("This event hasn't started yet.")
        elif old == EventStatus.COMPLETED and event.status != EventStatus.PUBLISHED:
            raise ConflictError("A completed event can't be cancelled or moved back to draft.")

    @staticmethod
    def _assert_valid_dates(start: datetime, end: datetime) -> None:
        if end <= start:
            raise ValidationError("The event must end after it starts.")

    async def list_events(
        self, *, sort_by: str = "soonest", offset: int = 0, limit: int = 20, **filters
    ) -> tuple[list[Event], int]:
        """One page of matching events, plus how many match in total."""
        events = await self.event_repo.list_filtered(
            sort_by=sort_by, offset=offset, limit=limit, **filters
        )
        return events, await self.event_repo.count_filtered(**filters)

    async def _get_viewable(self, event_id: uuid.UUID, viewer: User | None) -> Event:
        """
        Loads an event the viewer may open. Drafts are reported as "not found"
        so a link doesn't even confirm that they exist, except to:
        - admins and the event's own organizer
        - volunteers still signed up, since unpublishing keeps their spot and
          they need the page to cancel it
        """
        event = await self.event_repo.get_by_id(event_id)
        if event and (
            event.status != EventStatus.DRAFT or await self._can_view_draft(event, viewer)
        ):
            return event
        raise NotFoundError("Event not found.")

    async def _can_view_draft(self, event: Event, viewer: User | None) -> bool:
        if viewer is None:
            return False
        if viewer.role == UserRole.ADMIN or event.organizer_id == viewer.id:
            return True
        registration = await self.registration_repo.get_by_event_and_user(event.id, viewer.id)
        return registration is not None and registration.status != RegistrationStatus.CANCELLED

    async def get_event_detail(self, event_id: uuid.UUID, viewer: User | None) -> EventDetail:
        event = await self._get_viewable(event_id, viewer)

        registered_count = await self.event_repo.count_active_registrations(event_id)
        spots_remaining = (
            max(event.capacity - registered_count, 0) if event.capacity is not None else None
        )

        return EventDetail(
            **EventPublic.model_validate(event).model_dump(),
            registered_count=registered_count,
            spots_remaining=spots_remaining,
        )

    async def get_similar_events(
        self, event_id: uuid.UUID, viewer: User | None, limit: int = 5
    ) -> list[Event]:
        event = await self._get_viewable(event_id, viewer)
        return await self.event_repo.list_similar(event, limit=limit)

    async def get_events_near_me(self, user: User, limit: int = 20) -> list[Event]:
        """Upcoming, published events in the caller's saved dzongkhag. Empty
        list (not an error) if they haven't set a Bhutan address yet."""
        if not user.address_id or self.address_repo is None:
            return []

        dzongkhag_name = await self.address_repo.get_dzongkhag_name(user.address_id)
        if not dzongkhag_name:
            return []

        return await self.event_repo.list_filtered(
            status=EventStatus.PUBLISHED,
            dzongkhag=dzongkhag_name,
            upcoming_only=True,
            limit=limit,
        )

    async def create_event(self, data: EventCreate, organizer: User) -> Event:
        self._assert_valid_dates(data.start_datetime, data.end_datetime)
        event = Event(**data.model_dump(), organizer_id=organizer.id)
        return await self.event_repo.create(event)

    async def update_event(self, event_id: uuid.UUID, data: EventUpdate, actor: User) -> Event:
        event = await self.event_repo.get_for_update(event_id)
        if not event:
            raise NotFoundError("Event not found.")
        self._assert_can_manage(event, actor)

        was_cancelled = event.status == EventStatus.CANCELLED
        changes = data.model_dump(exclude_unset=True)
        # Everyone was told it's off and may have made other plans.
        if was_cancelled and changes.get("status", event.status) != EventStatus.CANCELLED:
            raise ConflictError("A cancelled event can't be reopened. Create a new one instead.")
        before = _time_and_place(event)
        old_status = event.status
        for field, value in changes.items():
            setattr(event, field, value)
        if changes.keys() & {"start_datetime", "end_datetime"}:
            self._assert_valid_dates(event.start_datetime, event.end_datetime)
        if event.status != old_status:
            self._assert_can_change_status(event, old_status)

        event = await self.event_repo.save(event)
        if event.status == EventStatus.CANCELLED and not was_cancelled:
            await self._notify_participants(
                event,
                NotificationType.EVENT_CANCELLED,
                "Event cancelled",
                f'"{event.title}" has been cancelled.',
            )
        is_ahead = event.end_datetime > datetime.now(timezone.utc)
        if (
            _time_and_place(event) != before
            and is_ahead
            and event.status in (EventStatus.DRAFT, EventStatus.PUBLISHED)
        ):
            start = event.start_datetime.astimezone(BHUTAN_TIME)
            end = event.end_datetime.astimezone(BHUTAN_TIME)
            until = f"{end:%H:%M}" if end.date() == start.date() else f"{end:%d %B %Y at %H:%M}"
            place = ", ".join(filter(None, (event.location_detail, event.dzongkhag)))
            await self._notify_participants(
                event,
                NotificationType.GENERAL,
                "Event details changed",
                f'"{event.title}" has a new time or place: '
                f"{start:%d %B %Y at %H:%M} to {until} (Bhutan time) in {place}.",
            )
        # A higher capacity may have made room.
        await self.waitlist.fill_free_spots(event)
        return event

    async def _notify_participants(
        self, event: Event, type: NotificationType, title: str, message: str
    ) -> None:
        """Tells everyone still signed up, including the waitlist."""
        for registration in await self.registration_repo.list_for_event(event.id):
            if registration.status == RegistrationStatus.CANCELLED:
                continue
            await self.notification_service.notify(
                user_id=registration.user_id,
                type=type,
                title=title,
                message=message,
                related_entity_id=event.id,
            )

    async def delete_event(self, event_id: uuid.UUID, actor: User) -> None:
        event = await self.event_repo.get_for_update(event_id)
        if not event:
            raise NotFoundError("Event not found.")
        if actor.role != UserRole.ADMIN:
            raise ForbiddenError("Only admins can delete events. Cancel the event instead.")
        # Registrations and attendance cascade with the event, so deleting one
        # that people took part in would erase their volunteering history.
        if await self.event_repo.has_participation(event_id):
            raise ConflictError(
                "This event has registrations or attendance records and can't be deleted. "
                "Cancel it instead."
            )
        await self.event_repo.delete(event)
