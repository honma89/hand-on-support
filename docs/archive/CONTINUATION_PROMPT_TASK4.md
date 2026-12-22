# Continuation Prompt: Task 4 — Pagination, Filtering, Admin Delete, and docs/ROLES.md

You are continuing work on "Hand On Support," an existing full-stack
volunteer management platform for Bhutan. Unzip the attached project and
treat it as source of truth over anything below that conflicts with the
actual code.

## Tech stack
Next.js 15 (App Router) + TypeScript + Tailwind + TanStack Query on the
frontend; FastAPI + SQLAlchemy 2.0 (async) + Alembic + PostgreSQL on the
backend; JWT access/refresh tokens in HttpOnly cookies; router -> service
-> repository -> schema/model architecture throughout.

## What's done and verified (don't re-litigate)

**Task 1 — Route guarding (complete, live-tested):**
`frontend/src/middleware.ts` verifies the `access_token` cookie's JWT
(via `jose`, same `JWT_SECRET_KEY` as the backend -- must match exactly,
see `frontend/.env.local.example`) and enforces: public
(`/`, `/events`, `/events/[id]`, `/organization`, `/about`, `/login`,
`/register`), authenticated-only (`/dashboard`, `/leaderboard`,
`/notifications`, `/wellbeing`), admin-only (`/admin/*`), organizer-or-
admin (`/organizer/*`). Unauthenticated -> `/login?redirect=<path>`;
wrong-role -> `/?error=unauthorized` (shown via a dismissible banner).
**Important gotcha already fixed once:** the middleware matcher MUST
exclude `/api/*` or every API call (including anonymous public browsing)
breaks. Don't remove that exclusion.

**Task 2 — Organizer event permissions (complete, live-tested with two
separate organizer accounts):**
- Backend visibility rule (`app/repositories/event_repository.py`
  `list_filtered`, `app/routers/events.py` `list_events`): an organizer's
  default view (no `organizer_id` param) is `status=published (any
  organizer) OR organizer_id=me (any status)` -- a genuine SQL OR, not
  just an AND filter. Passing `organizer_id=someone-else` does NOT leak
  that person's drafts; it's ignored and the standard coordination view
  is returned instead. Passing `organizer_id=self` gives a pure
  "my events, any status" view.
- Manage permission (`_assert_can_manage` in
  `app/services/event_service.py`) was already correct before this work
  started -- organizer can only edit/publish/cancel their own events,
  admin can manage anything. Do not loosen this.
- Frontend: `/organizer` shows "My Events" (full management) + "Published
  by Other Organizers" (read-only) as two separately-filtered sections
  of one `useCoordinationEvents()` call -- manage controls only render
  in the "My Events" section, gated by `event.organizer_id === user.id`.
- Event creation lives at `/organizer/events/new` (NOT `/admin/events/new`
  -- that path was deleted). This matters because middleware blocks
  organizers from `/admin/*` entirely, so if you add new links to event
  creation/editing anywhere, point them at `/organizer/...`, not
  `/admin/...`, or organizers will get bounced.

**Task 3 — Image upload (complete, live-tested through the real Next.js
dev server with actual multipart requests, not just the backend):**
- `app/repositories/file_storage_repository.py` -> `app/services/
  upload_service.py` -> `app/routers/uploads.py` (`POST /api/v1/uploads/
  event-image`, organizer-or-admin only). Local disk storage under
  `backend/uploads/events/<uuid>.<ext>`, validated to JPEG/PNG/WebP,
  5MB cap. Explicitly local-disk for now, not cloud -- see the repository
  docstring for the swap point when that changes.
- Served via `StaticFiles` mount at `/uploads`, routed through both
  `nginx/nginx.conf` (Docker) and `next.config.ts` rewrites (local dev).
- Frontend: `useUploadEventImage()` hook in
  `frontend/src/lib/hooks/use-events.ts`. **Gotcha already fixed once:**
  do NOT set `Content-Type: multipart/form-data` manually on the axios
  request -- the browser must generate the boundary parameter itself.
  Set `headers: { "Content-Type": undefined }` to let it through, or the
  upload silently fails to parse on the backend.
- Create Event form (`frontend/src/app/organizer/events/new/page.tsx`)
  has both a file input (uploads immediately on selection, populates
  `image_url` via `setValue`) and a collapsed "paste a URL instead"
  fallback using the same underlying field.

## Task 4: Pagination, filtering, and admin-only delete

1. **Pagination + filtering** on:
   - `/admin/events` (admin sees all events, all statuses) -- add
     status/category/dzongkhag filters and offset/limit-based pagination.
     The backend `GET /events` already accepts `status`, `category`,
     `dzongkhag`, `offset`, `limit` -- confirm the admin page is actually
     using them (currently it just calls with `limit: 100` and no
     pagination controls).
   - `/organizer` (per Task 2's visibility rules -- don't change who can
     see what, just add pagination/filtering on top of the existing
     `useCoordinationEvents()` query).
   - Admin users list: check whether `GET /users` (see
     `app/routers/users.py`) already supports `offset`/`limit` before
     adding it -- if it does, the gap is likely just that
     `frontend/src/app/admin/users/page.tsx` doesn't expose pagination
     controls in the UI.

2. **Admin-only delete + organizer cancel semantics:**
   - Add a genuine `DELETE /api/v1/events/{id}` UI action, admin-only
     (the backend endpoint and `_assert_can_manage` already allow admin
     to delete -- confirm organizers get a 403 if they somehow reach it).
   - Organizers still cannot delete, only cancel (status change, already
     implemented).
   - Cancelled events should drop out of the *organizer's* default event
     list view but remain visible to admin, with a toggle to show/hide
     cancelled (default hidden for organizer view, default visible for
     admin -- or ask the user which default they prefer if it's not
     obvious from context).
   - **Before implementing delete:** check whether hard-deleting an event
     would orphan `event_registrations`, `attendance`, or
     `point_transactions` rows tied to that event (check the FK
     `ondelete` behavior on those tables' models -- e.g.
     `app/models/event_registration.py`, `app/models/attendance.py`,
     `app/models/point_transaction.py`). If those FKs are `CASCADE`,
     a hard delete will silently wipe attendance/points history for
     volunteers who already earned points from that event, which is
     probably NOT desired even for an admin-only action. If you find
     this is the case, either (a) confirm with the user whether that's
     acceptable, or (b) consider whether "cancelled" already covers the
     practical need and a genuine hard-delete should be restricted to
     events with zero registrations/attendance (i.e., delete is safe
     only for a mistake-cleanup case, not a real event with history).

3. **Write `docs/ROLES.md`** documenting exactly what volunteer,
   organizer, and admin can each do for events, badges, and user
   management -- this becomes the source of truth for future permission
   questions. Base it on what's actually enforced in code (grep
   `require_admin`, `require_organizer_or_admin`, `_assert_can_manage`,
   and the middleware's route tables), not assumptions.

## Conventions to follow
- router -> service -> repository -> schema/model on the backend, no
  exceptions.
- Migrations via `alembic revision --autogenerate`, never hand-edit
  schema.
- Frontend: use existing TanStack Query hooks in
  `frontend/src/lib/hooks/`, existing Tailwind design tokens
  (`tailwind.config.ts`, `globals.css`) -- don't introduce new colors.
- **Grep before adding any file** -- this codebase has previously
  suffered from duplicate/conflicting implementations merged in from
  different sessions, and from broken cross-references when routes get
  moved (see Task 2's `/admin/events/new` -> `/organizer/events/new`
  move, which required fixing 5 separate references across the
  codebase that weren't obvious from the file being moved).
- After any change: re-run `backend/scripts/smoke_test.py` AND
  `npx tsc --noEmit`, and don't stop at the type-checker -- several real
  bugs in this project (the multipart Content-Type issue, the
  organizer-locked-out-of-event-creation regression, an anonymous-user
  draft-event data leak) were only caught by actually running the dev
  servers and making real authenticated requests as each role, not by
  static analysis alone. Do the same here: log in as organizer and
  volunteer and confirm delete is genuinely unreachable for them, not
  just hidden in the UI.

Start wherever makes sense -- the FK/cascade investigation for delete
is probably the highest-risk item to get wrong, so consider checking
that first even before writing any pagination UI.
