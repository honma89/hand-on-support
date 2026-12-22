import uuid
from datetime import datetime, timezone

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.attendance import Attendance
from app.models.enums import (
    AttendanceStatus,
    EventStatus,
    NotificationType,
    PointTransactionType,
    RegistrationStatus,
    UserRole,
)
from app.models.event import Event
from app.models.user import User
from app.repositories.attendance_repository import AttendanceRepository
from app.repositories.event_repository import EventRepository
from app.repositories.registration_repository import RegistrationRepository
from app.schemas.attendance import AttendanceMarkRequest
from app.services.badge_service import BadgeService
from app.services.notification_service import NotificationService
from app.services.point_service import PointService


class AttendanceService:
    def __init__(
        self,
        attendance_repo: AttendanceRepository,
        event_repo: EventRepository,
        registration_repo: RegistrationRepository,
        point_service: PointService,
        badge_service: BadgeService | None = None,
        notification_service: NotificationService | None = None,
    ):
        self.attendance_repo = attendance_repo
        self.event_repo = event_repo
        self.registration_repo = registration_repo
        self.point_service = point_service
        self.badge_service = badge_service
        self.notification_service = notification_service

    def _assert_can_mark(self, event_organizer_id: uuid.UUID, actor: User) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if actor.role == UserRole.ORGANIZER and event_organizer_id == actor.id:
            return
        raise ForbiddenError("You do not have permission to mark attendance for this event.")

    @staticmethod
    def _assert_took_place(event: Event) -> None:
        if event.status not in (EventStatus.PUBLISHED, EventStatus.COMPLETED):
            raise ConflictError(f"You can't mark attendance for a {event.status.value} event.")
        if event.start_datetime > datetime.now(timezone.utc):
            raise ConflictError("You can mark attendance once the event has started.")

    async def mark_attendance(
        self, event_id: uuid.UUID, record: AttendanceMarkRequest, actor: User
    ) -> Attendance:
        # Locked, so saving twice at once can't award the points twice.
        event = await self.event_repo.get_for_update(event_id)
        if not event:
            raise NotFoundError("Event not found.")
        self._assert_can_mark(event.organizer_id, actor)
        # Attendance earns points, so nobody may award it to themselves.
        if record.user_id == actor.id:
            raise ForbiddenError("You can't mark your own attendance.")

        attendance = await self.attendance_repo.get_by_event_and_user(event_id, record.user_id)
        # Taking back an earlier mark is always possible.
        if attendance is None or record.status == AttendanceStatus.PRESENT:
            self._assert_took_place(event)
        if attendance:
            attendance.status = record.status
            attendance.marked_by_id = actor.id
        else:
            registration = await self.registration_repo.get_by_event_and_user(
                event_id, record.user_id
            )
            if not registration or registration.status != RegistrationStatus.REGISTERED:
                raise ConflictError("This person isn't registered for the event.")
            attendance = await self.attendance_repo.create(
                Attendance(
                    event_id=event_id,
                    user_id=record.user_id,
                    status=record.status,
                    marked_by_id=actor.id,
                )
            )

        # points_awarded says whether the volunteer currently holds this
        # event's points, so repeating a mark changes nothing.
        if record.status == AttendanceStatus.PRESENT and not attendance.points_awarded:
            await self._award(attendance, event, actor)
        elif record.status == AttendanceStatus.ABSENT and attendance.points_awarded:
            await self._revoke(attendance, event, actor)

        return await self.attendance_repo.save(attendance)

    async def _award(self, attendance: Attendance, event: Event, actor: User) -> None:
        await self.point_service.award_points(
            user_id=attendance.user_id,
            amount=event.points_reward,
            description=f'Attended "{event.title}"',
            event_id=event.id,
            transaction_type=PointTransactionType.EARNED,
            created_by_id=actor.id,
        )
        attendance.points_awarded = True

        if self.notification_service:
            await self.notification_service.notify(
                user_id=attendance.user_id,
                type=NotificationType.POINTS_AWARDED,
                title=f"+{event.points_reward} points earned",
                message=f'You earned {event.points_reward} points for attending "{event.title}".',
                related_entity_id=event.id,
            )
        if self.badge_service:
            await self.badge_service.evaluate_and_award(attendance.user_id)

    async def _revoke(self, attendance: Attendance, event: Event, actor: User) -> None:
        """Undoes _award after a mistake. Badges already earned are kept."""
        amount = await self.point_service.revoke_event_points(
            user_id=attendance.user_id,
            event_id=event.id,
            description=f'Attendance corrected for "{event.title}"',
            actor_id=actor.id,
        )
        attendance.points_awarded = False

        if self.notification_service and amount:
            await self.notification_service.notify(
                user_id=attendance.user_id,
                type=NotificationType.ATTENDANCE_MARKED,
                title="Attendance corrected",
                message=f'You were marked absent from "{event.title}", so its {amount} points were removed.',
                related_entity_id=event.id,
            )

    async def mark_bulk(
        self, event_id: uuid.UUID, records: list[AttendanceMarkRequest], actor: User
    ) -> list[Attendance]:
        # Same order every time, so two events being saved at once can't end up
        # waiting for each other's volunteers.
        ordered = sorted(records, key=lambda record: record.user_id)
        return [await self.mark_attendance(event_id, record, actor) for record in ordered]

    async def list_for_event(self, event_id: uuid.UUID, actor: User) -> list[Attendance]:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise NotFoundError("Event not found.")
        self._assert_can_mark(event.organizer_id, actor)
        return await self.attendance_repo.list_for_event(event_id)

    async def list_for_user(self, user_id: uuid.UUID) -> list[Attendance]:
        return await self.attendance_repo.list_for_user(user_id)
