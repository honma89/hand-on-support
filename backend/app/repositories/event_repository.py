import uuid

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance import Attendance
from app.models.enums import EventStatus, RegistrationStatus
from app.models.event import Event
from app.models.event_registration import EventRegistration


class EventRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, event_id: uuid.UUID) -> Event | None:
        return await self.db.get(Event, event_id)

    async def get_for_update(self, event_id: uuid.UUID) -> Event | None:
        """
        Loads an event and locks it until the transaction ends, so requests
        that change its sign-ups or attendance run one at a time. Without this,
        simultaneous sign-ups can all see the same last free seat.
        """
        result = await self.db.execute(
            select(Event)
            .where(Event.id == event_id)
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def create(self, event: Event) -> Event:
        self.db.add(event)
        await self.db.flush()
        await self.db.refresh(event)
        return event

    async def save(self, event: Event) -> Event:
        await self.db.flush()
        await self.db.refresh(event)
        return event

    async def delete(self, event: Event) -> None:
        await self.db.delete(event)
        await self.db.flush()

    @staticmethod
    def _filtered(
        status: EventStatus | None = None,
        category: str | None = None,
        dzongkhag: str | None = None,
        upcoming_only: bool = False,
        organizer_id: uuid.UUID | None = None,
        visible_to_organizer_id: uuid.UUID | None = None,
        exclude_organizer_id: uuid.UUID | None = None,
        q: str | None = None,
    ) -> Select[tuple[Event]]:
        """Single definition of the list filters, so a page and its total can't disagree."""
        query = select(Event)
        if visible_to_organizer_id:
            # What an organizer may see: everyone's published events, plus
            # their own in any status. The filters below only narrow this.
            query = query.where(
                or_(
                    Event.status == EventStatus.PUBLISHED,
                    Event.organizer_id == visible_to_organizer_id,
                )
            )
        if status:
            query = query.where(Event.status == status)
        if category:
            query = query.where(Event.category == category)
        if dzongkhag:
            query = query.where(Event.dzongkhag == dzongkhag)
        if upcoming_only:
            query = query.where(Event.start_datetime >= func.now())
        if organizer_id:
            query = query.where(Event.organizer_id == organizer_id)
        if exclude_organizer_id:
            query = query.where(Event.organizer_id != exclude_organizer_id)
        if q:
            # autoescape: "%" and "_" in a search must match literally.
            query = query.where(
                or_(
                    Event.title.icontains(q, autoescape=True),
                    Event.description.icontains(q, autoescape=True),
                    Event.category.icontains(q, autoescape=True),
                )
            )
        return query

    async def count_filtered(self, **filters) -> int:
        """Total matches for the same filters list_filtered accepts."""
        matches = self._filtered(**filters).subquery()
        result = await self.db.execute(select(func.count()).select_from(matches))
        return int(result.scalar_one())

    async def list_filtered(
        self,
        *,
        sort_by: str = "soonest",
        offset: int = 0,
        limit: int = 20,
        **filters,
    ) -> list[Event]:
        query = self._filtered(**filters)

        if sort_by == "popular":
            registered_count = (
                select(func.count())
                .select_from(EventRegistration)
                .where(
                    EventRegistration.event_id == Event.id,
                    EventRegistration.status == RegistrationStatus.REGISTERED,
                )
                .correlate(Event)
                .scalar_subquery()
            )
            query = query.order_by(registered_count.desc(), Event.start_datetime.asc())
        elif sort_by == "newest":
            query = query.order_by(Event.created_at.desc())
        elif sort_by == "latest":
            query = query.order_by(Event.start_datetime.desc())
        else:  # "soonest" (default)
            query = query.order_by(Event.start_datetime.asc())

        # Unique tie-breaker: without it, events sharing a sort value could
        # repeat or go missing between pages.
        query = query.order_by(Event.id).offset(offset).limit(limit)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def list_similar(self, event: Event, limit: int = 5) -> list[Event]:
        """Other upcoming, published events in the same category - falls
        back to the same dzongkhag if nothing else matches the category."""
        base_query = select(Event).where(
            Event.id != event.id,
            Event.status == EventStatus.PUBLISHED,
            Event.start_datetime >= func.now(),
        )

        by_category = await self.db.execute(
            base_query.where(Event.category == event.category)
            .order_by(Event.start_datetime.asc())
            .limit(limit)
        )
        matches = list(by_category.scalars().all())
        if len(matches) >= limit:
            return matches

        seen_ids = {e.id for e in matches}
        by_location = await self.db.execute(
            base_query.where(Event.dzongkhag == event.dzongkhag)
            .order_by(Event.start_datetime.asc())
            .limit(limit)
        )
        for e in by_location.scalars().all():
            if e.id not in seen_ids:
                matches.append(e)
                seen_ids.add(e.id)
            if len(matches) >= limit:
                break

        return matches[:limit]

    async def has_participation(self, event_id: uuid.UUID) -> bool:
        """True if anyone ever registered (even if since cancelled) or has attendance recorded."""
        query = select(
            or_(
                exists().where(EventRegistration.event_id == event_id),
                exists().where(Attendance.event_id == event_id),
            )
        )
        result = await self.db.execute(query)
        return bool(result.scalar_one())

    async def count_active_registrations(self, event_id: uuid.UUID) -> int:
        query = select(func.count()).select_from(EventRegistration).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == RegistrationStatus.REGISTERED,
        )
        result = await self.db.execute(query)
        return int(result.scalar_one())
