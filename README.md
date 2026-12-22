# Hand On Support

Volunteer management platform for Bhutan — connects volunteers with
community service opportunities and rewards participation via the
**Point Bank** gamification system.

## Stack

- **Frontend:** Next.js 15 (App Router), TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Hook Form, Zod
- **Backend:** FastAPI, SQLAlchemy 2.0 (async), Alembic, Pydantic v2
- **Database:** PostgreSQL
- **Auth:** JWT access tokens + refresh tokens in HttpOnly cookies
- **Infra:** Docker, Docker Compose, Nginx

## Architecture

```
hand-on-support/
├── backend/                # FastAPI app (owns all business logic + DB access)
│   ├── app/
│   │   ├── core/           # config, security utilities
│   │   ├── db/             # engine, session, Base
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic request/response schemas
│   │   ├── repositories/   # DB query layer (no business logic)
│   │   ├── services/       # business logic (uses repositories)
│   │   ├── routers/        # FastAPI route handlers (thin, call services)
│   │   └── main.py         # app entrypoint
│   └── alembic/            # DB migrations
├── frontend/                # Next.js app (never touches Postgres directly)
│   └── src/
│       ├── app/             # App Router pages/layouts
│       ├── components/      # UI + providers
│       └── lib/             # api client, utils
└── nginx/                   # reverse proxy: routes /api/* -> backend, / -> frontend
```

**Rule:** The frontend only ever talks to the backend over REST
(`/api/v1/...`). All business logic, validation, and persistence live in
FastAPI. Every backend module follows `router -> service -> repository -> model`.

## Local development (Docker Compose)

```bash
cp backend/.env.example backend/.env
# edit backend/.env and set a real JWT_SECRET_KEY

cp frontend/.env.local.example frontend/.env.local
# edit frontend/.env.local and set JWT_SECRET_KEY to the EXACT SAME value
# as backend/.env -- middleware.ts uses this to verify the auth cookie
# for route guarding (login/role redirects). If these two values don't
# match, every authenticated page will redirect to /login.

docker compose up --build
```

- App (via Nginx): http://localhost
- Backend API docs: http://localhost/api/docs
- Postgres: localhost:5432 (user/pass/db: `handonsupport`)

## Local development (without Docker)

**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # point DATABASE_URL at a local Postgres
uvicorn app.main:app --reload
```

**Frontend**
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

## Database migrations

```bash
cd backend
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

Run `alembic upgrade head` after every `git pull` too: the backend expects the
newest tables. Logging in, for example, needs the `auth_sessions` table.

## Safety rules

- An event awards at most 100 points (`MAX_EVENT_POINTS` in
  `backend/app/schemas/event.py` and `frontend/src/lib/constants/bhutan.ts`).
- Attendance can be marked once an event has started, for people who signed up,
  and never for yourself. Changing "present" to "absent" takes the points back.
- After 10 failed logins in 15 minutes, an email address has to wait
  (`LOGIN_MAX_ATTEMPTS` and `LOGIN_WINDOW_MINUTES` in `.env`).
- Logging out ends the session on the server, not just in the browser.

## Modules implemented so far

- [x] Module 0 — Project Foundation & Scaffolding
- [x] Module 1 — Authentication
- [x] Module 2 — User Profiles
- [x] Module 3 — Events
- [x] Module 4 — Event Registration
- [x] Module 5 — Attendance
- [x] Module 6 — Point Bank
- [x] Module 7 — Leaderboards
- [x] Module 8 — Badges
- [x] Module 9 — Admin Dashboard
- [x] Module 10 — Analytics
- [x] Module 11 — Notifications

All modules verified end-to-end against a real Postgres database via
`backend/scripts/smoke_test.py` (register → login → role promotion → badge
creation → event publish → registration → attendance → automatic point
award → automatic badge award → leaderboard → notifications → admin
dashboard → analytics). Frontend pages (login, register, events list/detail,
dashboard, leaderboard, notifications, admin dashboard) type-check and
production-build cleanly against this API contract.

### Known gaps / next steps
- No point-redemption screen (the backend endpoint exists), no event delete
  button, and no `docs/ROLES.md` yet.
- Donations, announcements, documents, media, departments, recognitions,
  activities and volunteer records are backend code only and not connected --
  see `BACKEND_FIXES.md`.
- No automated `pytest` suite. `backend/scripts/smoke_test.py` and
  `backend/scripts/regression_test.py` are manual scripts; run them against a
  disposable database (`pip install -r requirements-dev.txt` first).
- The Docker setup runs development servers, not production builds.

### Behaviour worth knowing
- **Sessions:** access tokens last 15 minutes and are renewed automatically
  (`frontend/src/lib/session.ts`) for as long as the refresh token is valid.
- **Deleting events:** admins only, and only if nobody ever registered or
  attended. Otherwise cancel the event, which keeps volunteers' history.
- **Cancelling events:** registered and waitlisted volunteers get an in-app
  notification.
- **Lists:** `GET /events` and `GET /users` return one page (`offset`/`limit`)
  and the total number of matches in the `X-Total-Count` header.

### Reference material
- `docs/design/` -- original Stitch designs and project plan
- `docs/archive/` -- handover notes from earlier versions
