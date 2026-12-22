import uuid

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.enums import EventStatus, NotificationType, RegistrationStatus, UserRole
from app.models.event import Event
from app.models.user import User
from app.repositories.address_repository import AddressRepository
from app.repositories.event_repository import EventRepository
from app.repositories.registration_repository import RegistrationRepository
from app.schemas.event import EventCreate, EventDetail, EventPublic, EventUpdate
from app.services.notification_service import NotificationService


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

    @staticmethod
    def _assert_can_manage(event: Event, actor: User) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if actor.role == UserRole.ORGANIZER and event.organizer_id == actor.id:
            return
        raise ForbiddenError("You do not have permission to manage this event.")

    async def list_events(
        self,
        status: EventStatus | None = None,
        category: str | None = None,
        dzongkhag: str | None = None,
        upcoming_only: bool = False,
        organizer_id: uuid.UUID | None = None,
        visible_to_organizer_id: uuid.UUID | None = None,
        q: str | None = None,
        sort_by: str = "soonest",
        offset: int = 0,
        limit: int = 20,
    ) -> list[Event]:
        return await self.event_repo.list_filtered(
            status=status,
            category=category,
            dzongkhag=dzongkhag,
            upcoming_only=upcoming_only,
            organizer_id=organizer_id,
            visible_to_organizer_id=visible_to_organizer_id,
            q=q,
            sort_by=sort_by,
            offset=offset,
            limit=limit,
        )

    async def get_event_detail(self, event_id: uuid.UUID) -> EventDetail:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise NotFoundError("Event not found.")

        registered_count = await self.event_repo.count_active_registrations(event_id)
        spots_remaining = (
            max(event.capacity - registered_count, 0) if event.capacity is not None else None
        )

        return EventDetail(
            **EventPublic.model_validate(event).model_dump(),
            registered_count=registered_count,
            spots_remaining=spots_remaining,
        )

    async def get_similar_events(self, event_id: uuid.UUID, limit: int = 5) -> list[Event]:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise NotFoundError("Event not found.")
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
        event = Event(**data.model_dump(), organizer_id=organizer.id)
        return await self.event_repo.create(event)

    async def update_event(self, event_id: uuid.UUID, data: EventUpdate, actor: User) -> Event:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise NotFoundError("Event not found.")
        self._assert_can_manage(event, actor)

        was_cancelled = event.status == EventStatus.CANCELLED
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(event, field, value)

        event = await self.event_repo.save(event)
        if event.status == EventStatus.CANCELLED and not was_cancelled:
            await self._notify_cancelled(event)
        return event

    async def _notify_cancelled(self, event: Event) -> None:
        """Tells everyone still signed up (including the waitlist) that the event is off."""
        for registration in await self.registration_repo.list_for_event(event.id):
            if registration.status == RegistrationStatus.CANCELLED:
                continue
            await self.notification_service.notify(
                user_id=registration.user_id,
                type=NotificationType.EVENT_CANCELLED,
                title="Event cancelled",
                message=f'"{event.title}" has been cancelled.',
                related_entity_id=event.id,
            )

    async def delete_event(self, event_id: uuid.UUID, actor: User) -> None:
        event = await self.event_repo.get_by_id(event_id)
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
