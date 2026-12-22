# Hand On Support — Continuation Prompt

You are continuing work on an existing full-stack project called "Hand On
Support" — a volunteer management platform for Bhutan with a gamified
Point Bank rewards system. I'm attaching the current project as a zip.
Unzip it and treat it as the source of truth over anything I say below
that conflicts with the actual code.

## Tech stack
- Frontend: Next.js 15 (App Router), TypeScript, Tailwind CSS, TanStack
  Query, React Hook Form + Zod
- Backend: FastAPI, SQLAlchemy 2.0 (async, asyncpg driver), Alembic,
  Pydantic v2
- Database: PostgreSQL
- Auth: JWT access + refresh tokens in HttpOnly cookies
- Architecture: strict separation — routers -> services -> repositories ->
  models/schemas on the backend; the frontend never talks to Postgres
  directly, only REST calls to `/api/v1/*`

## Current state (verified working)
The backend has 11 modules, all working and covered by an end-to-end
smoke test at `backend/scripts/smoke_test.py` (register -> login ->
badge creation -> event -> registration -> attendance -> automatic point
award -> automatic badge award -> leaderboard -> notifications -> admin
dashboard -> analytics). Run it with:
```
cd backend && python -m venv .venv && ./.venv/bin/pip install -r requirements.txt
# set up backend/.env from .env.example, point at a real Postgres
./.venv/bin/alembic upgrade head
PYTHONPATH=. ./.venv/bin/python scripts/smoke_test.py
```

**Important:** there's a second, separate feature set in this codebase
(`app/routers/volunteers.py`, `locations.py`, `departments.py`,
`activities.py`, `recognitions.py`, `media.py`, `documents.py`,
`announcements.py`, `donations.py`, plus their models) covering an "org
schema" (Bhutan dzongkhag/dungkhag/gewog hierarchy, departments,
volunteers, donations, etc.). Its tables exist in the database (added via
migration `f3a91c7b2e4d`, which correctly builds on top of the core
schema's `e74810f03c36`), but **these routers are not wired into
`main.py`** and are not used by the frontend yet. Don't assume they work
end-to-end — they haven't been smoke-tested. There's also an archived,
superseded migration chain in `backend/alembic/versions_archived_superseded/`
— leave it alone, it's not part of the active migration history.

The frontend has all core pages built and restyled to match a Stitch-
exported design system (see `frontend/tailwind.config.ts` and
`frontend/src/app/globals.css` for the full color/spacing/typography
token set — Bhutanese warm-yellow/deep-orange palette, Montserrat
headings, Inter body text, `glass-card`/`btn-primary`/`btn-secondary`
utility classes, Material Symbols Outlined icons). Pages done: home,
login, register (3-step: Personal Info -> Address -> Declaration),
events list/detail, dashboard (Point Bank: stats, level progress bar,
badges, activity history, leaderboard preview), leaderboard,
notifications, admin dashboard, and a static Organization Structure
(organogram) page at `/organization`.

## What's NOT done yet
1. **Wellbeing page** (`/wellbeing`) — not built. Per the original design
   brief: cards for "Spiritual Guidance," "Group Hiking," and "Mental
   Wellness" with serene imagery and clear action links. Add it to the
   `navItems` array in `frontend/src/components/layout/side-nav.tsx`
   (already has an entry pointing at `/wellbeing`, just needs the page).
2. The org-schema backend routers (volunteers/locations/departments/etc.)
   are not wired into `main.py` and have no frontend pages. Wiring them
   in is a substantial task — read their imports first (they use
   `app.db.session`/`app.deps` same as the core routers per the last fix,
   but double check).
3. No `pytest` suite — only the manual `smoke_test.py` script.
4. No frontend route guarding — pages don't redirect unauthenticated
   users away from `/dashboard` etc.
5. Admin UI for creating events/badges doesn't exist yet — those actions
   currently require calling the API directly (e.g. via `/api/docs`
   Swagger UI).

## Conventions to follow
- Backend: every new feature gets `router -> service -> repository ->
  schema/model`, matching the existing modules exactly (look at
  `app/routers/badges.py` + `app/services/badge_service.py` +
  `app/repositories/badge_repository.py` as the canonical example).
- Migrations: `alembic revision --autogenerate`, never hand-edit schema
  without a migration.
- Frontend: use the existing hooks in `frontend/src/lib/hooks/` (TanStack
  Query) rather than raw fetch calls; add new hooks there following the
  same pattern. Use the Tailwind design tokens already defined — don't
  introduce new ad-hoc colors.
- Before adding any new file, check whether something similar already
  exists — this codebase has previously suffered from duplicate/
  conflicting implementations being merged in from different sessions.
  When in doubt, grep first.

Please continue from here. Confirm what you'd like to tackle first, or
just start with the Wellbeing page since that's the most clearly-scoped
remaining piece.
