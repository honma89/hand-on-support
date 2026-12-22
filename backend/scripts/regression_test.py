"""
Manual regression checks for session refresh, event deletion rules and
cancellation notices. Like smoke_test.py it writes test rows, so run it
against a disposable database only:

    pip install -r requirements-dev.txt
    alembic upgrade head
    python -m scripts.regression_test
"""
import asyncio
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

    for client in (admin, organizer, registered, waitlisted, withdrawn):
        await client.aclose()
    print("\nALL REGRESSION CHECKS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
