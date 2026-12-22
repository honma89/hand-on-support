"""
Manual regression checks for session refresh, event visibility, deletion
rules, cancellation notices, list paging and
privacy. Like smoke_test.py it writes test rows, so run it
against a disposable database only:

    pip install -r requirements-dev.txt
    alembic upgrade head
    python -m scripts.regression_test
"""
import asyncio
import re
import uuid

import httpx
from sqlalchemy import update

from app.db.session import AsyncSessionLocal
from app.main import app
from app.models.enums import UserRole
from app.models.user import User

API = "/api/v1"


async def make_user(role: UserRole = UserRole.VOLUNTEER) -> httpx.AsyncClient:
    """Registers a user and returns a client holding only that user's cookies."""
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    creds = {"email": f"{role.value}_{uuid.uuid4().hex[:8]}@example.com", "password": "TestPass123"}
    r = await client.post(f"{API}/auth/register", json={**creds, "full_name": f"Test {role.value}"})
    assert r.status_code == 201, r.text
    if role != UserRole.VOLUNTEER:
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(User).where(User.id == uuid.UUID(r.json()["user"]["id"])).values(role=role)
            )
            await session.commit()
        r = await client.post(f"{API}/auth/login", json=creds)
        assert r.status_code == 200, r.text
    return client


async def make_event(client: httpx.AsyncClient, **overrides) -> str:
    data = {
        "title": "Test event",
        "description": "Test",
        "category": "Environment",
        "dzongkhag": "Thimphu",
        "start_datetime": "2030-01-01T09:00:00Z",
        "end_datetime": "2030-01-01T12:00:00Z",
        "status": "published",
        **overrides,
    }
    r = await client.post(f"{API}/events", json=data)
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def cancelled_notices(client: httpx.AsyncClient) -> int:
    r = await client.get(f"{API}/notifications")
    assert r.status_code == 200, r.text
    return sum(n["type"] == "event_cancelled" for n in r.json())


async def expect(client: httpx.AsyncClient, method: str, path: str, status: int, **kwargs) -> None:
    r = await client.request(method, f"{API}{path}", **kwargs)
    assert r.status_code == status, f"{method} {path}: expected {status}, got {r.status_code} {r.text}"


async def listed(client: httpx.AsyncClient, tag: str, **params) -> set[str]:
    """Ids of this run's events (tagged in the title) that the client can list."""
    r = await client.get(f"{API}/events", params={"q": tag, "limit": 100, **params})
    assert r.status_code == 200, r.text
    return {e["id"] for e in r.json()}


async def main() -> None:
    admin = await make_user(UserRole.ADMIN)
    organizer = await make_user(UserRole.ORGANIZER)
    registered, waitlisted, withdrawn = [await make_user() for _ in range(3)]

    # Session refresh
    registered.cookies.delete("access_token")
    await expect(registered, "GET", "/auth/me", 401)
    await expect(registered, "POST", "/auth/refresh", 200)
    await expect(registered, "GET", "/auth/me", 200)
    print("OK session can be renewed after the access token expires")

    # Visibility
    tag = uuid.uuid4().hex
    other = await make_user(UserRole.ORGANIZER)
    my_id = (await organizer.get(f"{API}/auth/me")).json()["id"]
    other_id = (await other.get(f"{API}/auth/me")).json()["id"]
    my_draft = await make_event(organizer, title=tag, status="draft")
    mine = await make_event(organizer, title=tag)
    their_draft = await make_event(other, title=tag, status="draft")
    theirs = await make_event(other, title=tag)
    published = {mine, theirs}

    assert await listed(organizer, tag) == published | {my_draft}
    assert await listed(organizer, tag, status="published") == published
    assert await listed(organizer, tag, status="draft") == {my_draft}
    assert await listed(organizer, tag, organizer_id=my_id) == {my_draft, mine}
    assert await listed(organizer, tag, organizer_id=other_id) == {theirs}
    assert await listed(admin, tag) == published | {my_draft, their_draft}
    anonymous = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    for client in (registered, anonymous):
        assert await listed(client, tag) == published
        assert await listed(client, tag, status="draft") == published
    print("OK organizers see their own drafts and nobody else's")

    # Direct links
    for path in (f"/events/{my_draft}", f"/events/{my_draft}/similar"):
        for client, status in (
            (organizer, 200), (admin, 200), (other, 404), (registered, 404), (anonymous, 404)
        ):
            await expect(client, "GET", path, status)
    await expect(anonymous, "GET", f"/events/{mine}", 200)

    # Unpublishing keeps volunteers' spots, so they can open it until they withdraw
    await expect(registered, "POST", f"/events/{mine}/register", 201)
    await expect(organizer, "PATCH", f"/events/{mine}", 200, json={"status": "draft"})
    await expect(registered, "GET", f"/events/{mine}", 200)
    await expect(withdrawn, "GET", f"/events/{mine}", 404)
    await expect(registered, "DELETE", f"/events/{mine}/register", 200)
    await expect(registered, "GET", f"/events/{mine}", 404)

    await expect(other, "PATCH", f"/events/{theirs}", 200, json={"status": "cancelled"})
    await expect(anonymous, "GET", f"/events/{theirs}", 200)
    print("OK draft links only open for people entitled to see them")

    # Deletion
    empty = await make_event(organizer)
    await expect(organizer, "DELETE", f"/events/{empty}", 403)
    await expect(admin, "DELETE", f"/events/{empty}", 204)
    await expect(admin, "GET", f"/events/{empty}", 404)

    event = await make_event(organizer, capacity=1)
    await expect(withdrawn, "POST", f"/events/{event}/register", 201)
    await expect(withdrawn, "DELETE", f"/events/{event}/register", 200)
    await expect(admin, "DELETE", f"/events/{event}", 409)
    await expect(registered, "POST", f"/events/{event}/register", 201)
    await expect(waitlisted, "POST", f"/events/{event}/register", 201)
    await expect(admin, "DELETE", f"/events/{event}", 409)

    walk_in = await make_event(organizer)
    user_id = (await waitlisted.get(f"{API}/auth/me")).json()["id"]
    r = await organizer.post(
        f"{API}/events/{walk_in}/attendance", json={"user_id": user_id, "status": "present"}
    )
    if r.status_code == 201:  # attendance without a registration is allowed
        await expect(admin, "DELETE", f"/events/{walk_in}", 409)
    print("OK only admins can delete, and only events nobody took part in")

    # Cancellation
    await expect(organizer, "PATCH", f"/events/{event}", 200, json={"title": "Renamed event"})
    assert await cancelled_notices(registered) == 0
    for _ in range(2):  # repeating it must not notify twice
        await expect(organizer, "PATCH", f"/events/{event}", 200, json={"status": "cancelled"})
    assert await cancelled_notices(registered) == 1
    assert await cancelled_notices(waitlisted) == 1
    assert await cancelled_notices(withdrawn) == 0
    print("OK cancelling notifies registered and waitlisted volunteers once")

    # Privacy: no GET endpoint may show the organizer's contact details to
    # visitors or other volunteers. Covers every route, including future ones.
    phone = f"17{uuid.uuid4().int % 10**6:06}"
    await expect(organizer, "PUT", "/users/me", 200, json={"phone_number": phone})
    email = (await organizer.get(f"{API}/auth/me")).json()["email"]
    checked = 0
    for route in app.routes:
        if "GET" not in getattr(route, "methods", ()) or not route.path.startswith(API):
            continue
        path = re.sub(r"{(\w+)}", lambda m: event if m[1] == "event_id" else my_id, route.path)
        for client in (anonymous, withdrawn):
            body = (await client.get(path)).text
            assert email not in body and phone not in body, f"{path} leaks contact details"
        checked += 1
    assert checked > 20, checked
    await expect(anonymous, "GET", f"/users/{my_id}", 401)
    r = await withdrawn.get(f"{API}/users/{my_id}")
    assert r.status_code == 200 and not {"email", "phone_number", "role"} & r.json().keys()
    print(f"OK none of {checked} GET endpoints leak contact details")

    # Paging: identical start times, so only the tie-breaker keeps pages stable
    tag = uuid.uuid4().hex
    created = {await make_event(organizer, title=f"{tag} {n}") for n in range(5)}
    await make_event(other, title=tag)
    seen: list[str] = []
    for offset in (0, 2, 4):
        r = await organizer.get(
            f"{API}/events", params={"q": tag, "organizer_id": my_id, "offset": offset, "limit": 2}
        )
        assert r.headers["X-Total-Count"] == "5", r.headers
        seen += [e["id"] for e in r.json()]
    assert len(seen) == 5 and set(seen) == created
    assert len(await listed(organizer, tag, exclude_own=True)) == 1
    assert len(await listed(anonymous, tag, exclude_own=True)) == 6  # no "own" when logged out

    async def users(**params) -> tuple[list[dict], int]:
        r = await admin.get(f"{API}/users", params=params)
        assert r.status_code == 200, r.text
        return r.json(), int(r.headers["X-Total-Count"])

    _, everyone = await users(limit=1)
    ids: list[str] = []
    for offset in range(0, everyone, 3):
        ids += [u["id"] for u in (await users(offset=offset, limit=3))[0]]
    assert len(ids) == len(set(ids)) == everyone
    assert [u["id"] for u in (await users(q=email.upper()))[0]] == [my_id]
    assert (await users(q=email.replace("_", "%")))[1] == 0  # wildcards match literally
    assert {u["role"] for u in (await users(role="organizer"))[0]} == {"organizer"}
    await expect(admin, "PUT", f"/users/{other_id}", 200, json={"is_active": False})
    assert other_id in {u["id"] for u in (await users(is_active=False, limit=200))[0]}
    assert other_id not in {u["id"] for u in (await users(is_active=True, limit=200))[0]}
    await expect(admin, "GET", f"/users/{other_id}", 404)  # deactivated
    await expect(organizer, "GET", "/users", 403)
    print("OK lists page without gaps or repeats and report correct totals")

    for client in (admin, organizer, other, anonymous, registered, waitlisted, withdrawn):
        await client.aclose()
    print("\nALL REGRESSION CHECKS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
