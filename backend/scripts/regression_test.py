"""
Manual regression checks for session refresh, event visibility, deletion
rules, cancellation notices, list paging, privacy, points, attendance,
overcrowding, waitlists, login limits, logout, input checks and accounts. Like smoke_test.py it writes test rows, so run it
against a disposable database only:

    pip install -r requirements-dev.txt
    alembic upgrade head
    python -m scripts.regression_test
"""
import asyncio
import re
import uuid
from datetime import datetime, timedelta, timezone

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


def hours_from_now(hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def under_way() -> dict[str, str]:
    """Dates of an event people can still join and be marked present at."""
    return {"start_datetime": hours_from_now(-1), "end_datetime": hours_from_now(2)}


async def user_id(client: httpx.AsyncClient) -> str:
    return (await client.get(f"{API}/auth/me")).json()["id"]


async def balance(client: httpx.AsyncClient) -> int:
    return (await client.get(f"{API}/points/me/balance")).json()["balance"]


async def check_points_and_attendance(
    admin: httpx.AsyncClient, organizer: httpx.AsyncClient
) -> None:
    volunteer, stranger = await make_user(), await make_user()
    volunteer_id = await user_id(volunteer)
    present = {"user_id": volunteer_id, "status": "present"}
    absent = {**present, "status": "absent"}

    upcoming = await make_event(organizer)
    await expect(volunteer, "POST", f"/events/{upcoming}/register", 201)
    await expect(organizer, "POST", f"/events/{upcoming}/attendance", 409, json=present)
    await expect(organizer, "POST", f"/events/{upcoming}/attendance", 409, json=absent)

    event = await make_event(organizer, points_reward=30, **under_way())
    path = f"/events/{event}/attendance"
    await expect(organizer, "POST", path, 409, json=present)  # never signed up
    await expect(volunteer, "POST", f"/events/{event}/register", 201)
    await expect(stranger, "POST", path, 403, json=present)
    # One bad record saves nothing
    bulk = {"records": [present, {**present, "user_id": await user_id(stranger)}]}
    await expect(organizer, "POST", f"{path}/bulk", 409, json=bulk)
    assert await balance(volunteer) == 0

    await expect(organizer, "POST", f"/events/{event}/register", 201)
    own = {"user_id": await user_id(organizer), "status": "present"}
    await expect(organizer, "POST", path, 403, json=own)
    await expect(admin, "POST", path, 201, json=own)
    assert await balance(organizer) == 30

    for record, expected in ((present, 30), (present, 30), (absent, 0), (absent, 0), (present, 30)):
        await expect(organizer, "POST", path, 201, json=record)
        assert await balance(volunteer) == expected
    # Corrections still work once the person has withdrawn or the event is off
    await expect(volunteer, "DELETE", f"/events/{event}/register", 200)
    await expect(organizer, "PATCH", f"/events/{event}", 200, json={"status": "cancelled"})
    await expect(organizer, "POST", path, 409, json=present)
    await expect(organizer, "POST", path, 201, json=absent)
    assert await balance(volunteer) == 0

    finished = await make_event(
        organizer, start_datetime=hours_from_now(-5), end_datetime=hours_from_now(-1)
    )
    await expect(volunteer, "POST", f"/events/{finished}/register", 409)

    # A cancelled event must not invite anyone off its waitlist
    full = await make_event(organizer, capacity=1)
    await expect(volunteer, "POST", f"/events/{full}/register", 201)
    await expect(stranger, "POST", f"/events/{full}/register", 201)
    await expect(organizer, "PATCH", f"/events/{full}", 200, json={"status": "cancelled"})
    await expect(volunteer, "DELETE", f"/events/{full}/register", 200)
    notices = (await stranger.get(f"{API}/notifications")).json()
    assert not any("off the waitlist" in n["title"] for n in notices)
    print("OK points only go to people who signed up and came, and corrections undo them")

    for client in (volunteer, stranger):
        await client.aclose()


async def notices(client: httpx.AsyncClient, title: str) -> int:
    items = (await client.get(f"{API}/notifications")).json()
    return sum(title in n["title"] for n in items)


async def check_event_changes(organizer: httpx.AsyncClient) -> None:
    a, b, c, d = [await make_user() for _ in range(4)]
    event = await make_event(organizer, capacity=1, location_detail="Clock Tower")

    async def statuses() -> list[str]:
        out = []
        for person in (a, b, c, d):
            mine = (await person.get(f"{API}/registrations/me")).json()
            out += [r["status"] for r in mine if r["event_id"] == event]
        return out

    for person in (a, b, c, d):
        await expect(person, "POST", f"/events/{event}/register", 201)
    assert await statuses() == ["registered", "waitlisted", "waitlisted", "waitlisted"]
    # b gives up their place and comes back: now behind c and d
    await expect(b, "DELETE", f"/events/{event}/register", 200)
    await expect(b, "POST", f"/events/{event}/register", 201)
    await expect(organizer, "PATCH", f"/events/{event}", 200, json={"capacity": 2})
    assert await statuses() == ["registered", "waitlisted", "registered", "waitlisted"]
    # Fewer seats never removes anyone, and leaving doesn't refill an overfull event
    await expect(organizer, "PATCH", f"/events/{event}", 200, json={"capacity": 1})
    await expect(a, "DELETE", f"/events/{event}/register", 200)
    assert await statuses() == ["cancelled", "waitlisted", "registered", "waitlisted"]
    await expect(organizer, "PATCH", f"/events/{event}", 200, json={"capacity": None})
    assert await statuses() == ["cancelled", "registered", "registered", "registered"]
    assert [await notices(p, "off the waitlist") for p in (a, b, c, d)] == [0, 1, 1, 1]
    print("OK the waitlist moves up in order when seats are added")

    changed = "Event details changed"
    for same in (
        {"title": "New name"},
        {"start_datetime": "2030-01-01T15:00:00+06:00", "location_detail": "Clock Tower"},
    ):
        await expect(organizer, "PATCH", f"/events/{event}", 200, json=same)
    assert await notices(b, changed) == 0
    move = {"start_datetime": "2030-01-01T10:00:00Z", "dzongkhag": "Paro"}
    await expect(organizer, "PATCH", f"/events/{event}", 200, json=move)
    assert [await notices(p, changed) for p in (a, b)] == [0, 1]
    message = (await b.get(f"{API}/notifications")).json()[0]["message"]
    assert "01 January 2030 at 16:00 to 18:00 (Bhutan time) in Clock Tower, Paro" in message, message
    # Moved and cancelled at once: only the cancellation matters
    both = {"dzongkhag": "Haa", "status": "cancelled"}
    await expect(organizer, "PATCH", f"/events/{event}", 200, json=both)
    assert await notices(b, changed) == 1 and await notices(b, "Event cancelled") == 1
    print("OK volunteers are told when the time or place changes")

    done = {"status": "completed"}
    for status in ("completed", "cancelled"):
        new = {
            "title": "Test event", "description": "Test", "category": "Other",
            "dzongkhag": "Paro", "status": status, **under_way(),
        }
        await expect(organizer, "POST", "/events", 422, json=new)
    future = await make_event(organizer)
    await expect(organizer, "PATCH", f"/events/{future}", 409, json=done)
    draft = await make_event(organizer, status="draft", **under_way())
    await expect(organizer, "PATCH", f"/events/{draft}", 409, json=done)
    current = await make_event(organizer, **under_way())
    await expect(a, "POST", f"/events/{current}/register", 201)
    await expect(organizer, "PATCH", f"/events/{current}", 200, json=done)
    await expect(b, "POST", f"/events/{current}/register", 409)
    present = {"user_id": await user_id(a), "status": "present"}
    await expect(organizer, "POST", f"/events/{current}/attendance", 201, json=present)
    for status, code in (("cancelled", 409), ("draft", 409), ("published", 200)):
        await expect(organizer, "PATCH", f"/events/{current}", code, json={"status": status})
    print("OK only events that took place can be completed")

    tag = uuid.uuid4().hex
    ids = [
        await make_event(organizer, title=f"{tag} 50% off", **under_way()),
        await make_event(organizer, title=f"{tag} 500 trees"),
    ]
    assert await listed(organizer, f"{tag} 50%") == {ids[0]}
    r = await organizer.get(f"{API}/events", params={"q": tag, "sort_by": "latest"})
    assert [e["id"] for e in r.json()] == ids[::-1]
    print("OK event search matches % literally and can list the latest first")
    for person in (a, b, c, d):
        await person.aclose()


async def check_accounts(admin: httpx.AsyncClient, organizer: httpx.AsyncClient) -> None:
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    name = f"mixed_{uuid.uuid4().hex[:8]}"
    account = {"password": "TestPass123", "full_name": "Test Mixed"}
    r = await client.post(f"{API}/auth/register", json={**account, "email": f"{name}@Example.com"})
    assert r.status_code == 201 and r.json()["user"]["email"] == f"{name}@example.com", r.text
    person_id = r.json()["user"]["id"]
    again = {**account, "email": f"{name.upper()}@example.com"}
    await expect(client, "POST", "/auth/register", 409, json=again)
    await expect(client, "POST", "/auth/login", 200, json=again)
    # Accounts created before this rule keep working
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(User)
            .where(User.id == uuid.UUID(person_id))
            .values(email=f"{name.upper()}@example.com")
        )
        await session.commit()
    await expect(client, "POST", "/auth/login", 200, json={**account, "email": f"{name}@example.com"})
    await expect(client, "POST", "/auth/register", 409, json={**account, "email": f"{name}@example.com"})
    print("OK email addresses ignore capital letters")

    bonus = {"user_id": person_id, "amount": 2_000_000, "description": "Test"}
    await expect(admin, "POST", "/points/adjust", 201, json=bonus)
    top = (await client.get(f"{API}/leaderboard")).json()
    assert top[0]["user_id"] == person_id, top[0]
    await expect(admin, "PUT", f"/users/{person_id}", 200, json={"is_active": False})
    top = (await organizer.get(f"{API}/leaderboard")).json()
    assert person_id not in {e["user_id"] for e in top}
    assert [e["rank"] for e in top] == list(range(1, len(top) + 1))
    print("OK deactivated people leave the leaderboard")

    # Only this run's admins, so leftovers from earlier runs don't matter
    second = await make_user(UserRole.ADMIN)
    pair = {await user_id(admin): admin, await user_id(second): second}
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(User)
            .where(User.role == UserRole.ADMIN, User.id.not_in(map(uuid.UUID, pair)))
            .values(role=UserRole.VOLUNTEER)
        )
        await session.commit()
    (first_id, one), (second_id, two) = pair.items()
    results = await asyncio.gather(
        one.put(f"{API}/users/{second_id}", json={"role": "volunteer"}),
        two.put(f"{API}/users/{first_id}", json={"is_active": False}),
    )
    codes = sorted(r.status_code for r in results)
    assert codes in ([200, 409], [200, 403], [200, 401]), codes
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(User)
            .where(User.id == uuid.UUID(first_id))
            .values(role=UserRole.ADMIN, is_active=True)
        )
        await session.execute(
            update(User).where(User.id == uuid.UUID(second_id)).values(role=UserRole.VOLUNTEER)
        )
        await session.commit()
    for change in ({"role": "organizer"}, {"is_active": False}):
        await expect(admin, "PUT", f"/users/{first_id}", 409, json=change)
    await expect(admin, "PUT", f"/users/{first_id}", 200, json={"full_name": "Still Admin"})
    print("OK there is always at least one active admin")
    for c in (client, second):
        await c.aclose()


async def check_simultaneous_requests(
    admin: httpx.AsyncClient, organizer: httpx.AsyncClient
) -> None:
    async def together(*requests) -> list[int]:
        return sorted(r.status_code for r in await asyncio.gather(*requests))

    people = [await make_user() for _ in range(6)]
    first, first_id = people[0], await user_id(people[0])

    for _ in range(3):
        event = await make_event(organizer, capacity=2)
        codes = await together(*(p.post(f"{API}/events/{event}/register") for p in people))
        assert codes == [201] * 6, codes
        detail = (await organizer.get(f"{API}/events/{event}")).json()
        assert detail["registered_count"] == 2, detail
        # Everyone with a spot leaves at once: two people move up, never more
        await together(*(p.delete(f"{API}/events/{event}/register") for p in people[:3]))
        detail = (await organizer.get(f"{API}/events/{event}")).json()
        assert detail["registered_count"] == 2, detail

    event = await make_event(organizer, points_reward=50, **under_way())
    codes = await together(*(first.post(f"{API}/events/{event}/register") for _ in range(5)))
    assert codes == [201, 409, 409, 409, 409], codes

    present = {"user_id": first_id, "status": "present"}
    codes = await together(
        *(organizer.post(f"{API}/events/{event}/attendance", json=present) for _ in range(5))
    )
    assert codes == [201] * 5, codes
    assert await balance(first) == 50

    spend = {"amount": 50, "description": "Reward"}
    codes = await together(*(first.post(f"{API}/points/me/redeem", json=spend) for _ in range(5)))
    assert codes.count(400) == 4 and await balance(first) == 0, codes

    # The same volunteers marked at two events at once, in opposite order,
    # each earning the same badge
    badge = {"name": f"Badge {uuid.uuid4().hex[:8]}", "description": "Test", "criteria_value": 1}
    badge["criteria_type"] = "events_attended"
    await expect(admin, "POST", "/badges", 201, json=badge)
    await expect(admin, "POST", "/badges", 409, json=badge)
    ids = [await user_id(p) for p in people[1:]]
    pair = [await make_event(organizer, **under_way()) for _ in range(2)]
    for event in pair:
        for person in people[1:]:
            await expect(person, "POST", f"/events/{event}/register", 201)
    codes = await together(
        *(
            organizer.post(
                f"{API}/events/{event}/attendance/bulk",
                json={"records": [{"user_id": i, "status": "present"} for i in order]},
            )
            for event, order in zip(pair, (ids, ids[::-1]))
        )
    )
    assert max(codes) < 300, codes
    for person in people[1:]:
        names = [b["badge"]["name"] for b in (await person.get(f"{API}/badges/me")).json()]
        assert names.count(badge["name"]) == 1, names
        assert await balance(person) == 20
    print("OK simultaneous requests can't overbook, double-award or double-spend")

    for person in people:
        await person.aclose()


async def check_login_and_logout() -> None:
    def new_client(cookies=None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test", cookies=cookies
        )

    person = await make_user()
    email = (await person.get(f"{API}/auth/me")).json()["email"]
    right = {"email": email, "password": "TestPass123"}
    wrong = {"email": email, "password": "not-the-password"}
    guesser = new_client()

    # Nine mistakes are fine, and logging in starts the count again
    for _ in range(2):
        for _ in range(9):
            await expect(guesser, "POST", "/auth/login", 401, json=wrong)
        await expect(guesser, "POST", "/auth/login", 200, json=right)
    # Guessing many at once doesn't get around the limit, nor does changing case
    guesses = [{**wrong, "email": email.upper() if n % 2 else email} for n in range(14)]
    results = await asyncio.gather(*(guesser.post(f"{API}/auth/login", json=g) for g in guesses))
    codes = [r.status_code for r in results]
    assert codes.count(401) <= 10 and set(codes) == {401, 429}, codes
    for _ in range(10 - codes.count(401)):
        await expect(guesser, "POST", "/auth/login", 401, json=wrong)
    r = await guesser.post(f"{API}/auth/login", json=right)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0, r.text
    await expect(person, "GET", "/auth/me", 200)  # already logged in: unaffected
    nobody = {"email": f"{uuid.uuid4().hex}@example.com", "password": "x"}
    codes = [(await guesser.post(f"{API}/auth/login", json=nobody)).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429], codes  # same answer, so it doesn't reveal accounts
    print("OK password guessing is limited")

    # Copies of both tokens must stop working when the person logs out
    person = await make_user()
    creds = {"email": (await person.get(f"{API}/auth/me")).json()["email"], "password": "TestPass123"}
    phone = new_client()
    await expect(phone, "POST", "/auth/login", 200, json=creds)
    copy = new_client(httpx.Cookies(person.cookies))
    await expect(copy, "GET", "/auth/me", 200)
    await expect(copy, "POST", "/auth/refresh", 200)
    await expect(person, "POST", "/auth/logout", 204)
    await expect(copy, "GET", "/auth/me", 401)
    await expect(copy, "POST", "/auth/refresh", 401)
    await expect(copy, "GET", "/events", 200)  # public pages still work
    await expect(phone, "GET", "/auth/me", 200)  # other devices stay logged in
    print("OK logging out ends that session everywhere, and only that one")

    laptop = new_client()
    await expect(laptop, "POST", "/auth/login", 200, json=creds)
    change = {"current_password": "TestPass123", "new_password": "NewPass456"}
    await expect(anonymous := new_client(), "POST", "/auth/change-password", 401, json=change)
    for bad, code in (
        ({"current_password": "not-the-password"}, 400),
        ({"new_password": "TestPass123"}, 400),
        ({"new_password": "short"}, 422),
    ):
        await expect(phone, "POST", "/auth/change-password", code, json={**change, **bad})
    await expect(laptop, "GET", "/auth/me", 200)  # failed changes log nobody out
    await expect(phone, "POST", "/auth/change-password", 204, json=change)
    await expect(phone, "GET", "/auth/me", 200)
    await expect(phone, "POST", "/auth/refresh", 200)
    await expect(laptop, "GET", "/auth/me", 401)
    await expect(laptop, "POST", "/auth/refresh", 401)
    await expect(laptop, "POST", "/auth/login", 401, json=creds)
    await expect(laptop, "POST", "/auth/login", 200, json={**creds, "password": "NewPass456"})
    wrong_change = {**change, "current_password": "guess"}
    for code in [400] * 10 + [429]:
        await expect(phone, "POST", "/auth/change-password", code, json=wrong_change)
    print("OK changing the password logs out other devices and can't be used to guess it")

    for client in (person, guesser, phone, copy, laptop, anonymous):
        await client.aclose()


async def check_input(admin: httpx.AsyncClient, organizer: httpx.AsyncClient) -> None:
    good = {
        "title": "Test event", "description": "Test", "category": "Other", "dzongkhag": "Thimphu",
        "start_datetime": "2030-01-01T09:00:00Z", "end_datetime": "2030-01-01T12:00:00Z",
    }
    event = await make_event(organizer)
    for bad in (
        {"title": "     "}, {"description": " "}, {"category": ""}, {"dzongkhag": ""},
        {"title": "bad\x00title"}, {"location_detail": "x" * 301},
        {"capacity": 0}, {"capacity": -5}, {"capacity": 2**31},
        {"points_reward": -1}, {"points_reward": 101}, {"points_reward": 10**6},
        {"end_datetime": "2030-01-01T09:00:00Z"}, {"end_datetime": "2029-01-01T09:00:00Z"},
        {"start_datetime": "2030-01-01T09:00:00"},
        {"image_url": "javascript:alert(1)"}, {"image_url": "//example.com/a.png"},
        {"image_url": "https://example.com/" + "a" * 500},
    ):
        for method, path, body in (
            ("POST", "/events", {**good, **bad}), ("PATCH", f"/events/{event}", bad)
        ):
            r = await organizer.request(method, f"{API}{path}", json=body)
            assert r.status_code in (400, 422), f"{method} {bad}: {r.status_code} {r.text}"
    required = ("title", "description", "category", "dzongkhag", "start_datetime",
                "end_datetime", "points_reward", "status")
    for field in required:
        await expect(organizer, "PATCH", f"/events/{event}", 422, json={field: None})
    clear = {"capacity": None, "image_url": None, "location_detail": None, "points_reward": 100}
    await expect(organizer, "PATCH", f"/events/{event}", 200, json=clear)
    image = {"image_url": "/uploads/events/a.jpg"}
    await expect(organizer, "PATCH", f"/events/{event}", 200, json=image)
    unknown_place = {"location_id": str(uuid.uuid4())}
    await expect(organizer, "PATCH", f"/events/{event}", 409, json=unknown_place)
    await expect(organizer, "PATCH", f"/events/{event}", 200, json={"status": "cancelled"})
    await expect(organizer, "PATCH", f"/events/{event}", 409, json={"status": "published"})

    await expect(organizer, "PUT", "/users/me", 422, json={"full_name": None})
    await expect(organizer, "GET", "/events", 422, params={"q": "a\x00b"})
    adjust = {"user_id": await user_id(organizer), "amount": 5, "description": "Test"}
    await expect(admin, "POST", "/points/adjust", 404, json={**adjust, "user_id": str(uuid.uuid4())})
    await expect(admin, "POST", "/points/adjust", 422, json={**adjust, "amount": 2**31})
    huge = {"amount": 2**31, "description": "Test"}
    await expect(organizer, "POST", "/points/me/redeem", 422, json=huge)
    for password in ("Test\x00Pass123", "x" * 200):
        login = {"email": "someone@example.com", "password": password}
        await expect(organizer, "POST", "/auth/login", 422, json=login)
    print("OK invalid input is refused with a clear answer")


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

    await check_points_and_attendance(admin, organizer)
    await check_simultaneous_requests(admin, organizer)
    await check_event_changes(organizer)
    await check_login_and_logout()
    await check_input(admin, organizer)
    await check_accounts(admin, organizer)

    for client in (admin, organizer, other, anonymous, registered, waitlisted, withdrawn):
        await client.aclose()
    print("\nALL REGRESSION CHECKS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
