from datetime import datetime, timezone

from app.models.enums import EventStatus, NotificationType, RegistrationStatus
from app.models.event import Event
from app.repositories.event_repository import EventRepository
from app.repositories.registration_repository import RegistrationRepository
from app.services.notification_service import NotificationService


class WaitlistService:
    def __init__(
        self,
        event_repo: EventRepository,
        registration_repo: RegistrationRepository,
        notification_service: NotificationService | None = None,
    ):
        self.event_repo = event_repo
        self.registration_repo = registration_repo
        self.notification_service = notification_service

    async def fill_free_spots(self, event: Event) -> None:
        """
        Moves people up from the waitlist, longest-waiting first, until the
        event is full. Does nothing once the event is over or called off. The
        caller must hold the event's lock (EventRepository.get_for_update).
        """
        if event.status not in (EventStatus.DRAFT, EventStatus.PUBLISHED):
            return
        if event.end_datetime <= datetime.now(timezone.utc):
            return

        free: int | None = None  # unlimited
        if event.capacity is not None:
            taken = await self.event_repo.count_active_registrations(event.id)
            free = max(event.capacity - taken, 0)

        for registration in await self.registration_repo.list_waitlisted(event.id, limit=free):
            registration.status = RegistrationStatus.REGISTERED
            await self.registration_repo.save(registration)
            if self.notification_service:
                await self.notification_service.notify(
                    user_id=registration.user_id,
                    type=NotificationType.EVENT_REGISTRATION,
                    title="You're off the waitlist!",
                    message=f'A spot opened up in "{event.title}" and you have been registered.',
                    related_entity_id=event.id,
                )
