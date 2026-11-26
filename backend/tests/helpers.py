import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

API = "/api/v1"
PASSWORD = "Passw0rdTest"
ADMIN = ("root-admin@themis-tests.com", "AdminPass123")
TASHKENT = timezone(timedelta(hours=5))


@dataclass
class Actor:
    email: str
    token: str
    user_id: str
    specialist_id: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@themis-tests.com"


def register(client: TestClient, role: str = "user", **overrides) -> Actor:
    email = overrides.pop("email", unique_email(role))
    body = {"email": email, "password": PASSWORD, "full_name": "Test Foydalanuvchi", "role": role}
    if role == "specialist":
        body["phone"] = "+998901234567"
        body["region"] = "tashkent_city"
    body.update(overrides)
    r = client.post(f"{API}/auth/register", json=body)
    assert r.status_code == 201, r.text
    data = r.json()
    return Actor(email, data["tokens"]["access_token"], data["profile"]["user_id"], data["specialist_id"],
                 {"refresh": data["tokens"]["refresh_token"]})


def login_admin(client: TestClient) -> Actor:
    r = client.post(f"{API}/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]})
    assert r.status_code == 200, r.text
    d = r.json()
    return Actor(ADMIN[0], d["tokens"]["access_token"], d["profile"]["user_id"])


def future_slot(days: int = 3, hour: int = 10, minute: int = 0) -> datetime:
    """A Tashkent-local time `days` from now, returned timezone-aware."""
    base = datetime.now(TASHKENT) + timedelta(days=days)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def make_approved_specialist(client: TestClient, admin: Actor, *, category: str = "labor", region: str = "tashkent_city",
                             price: int = 100_000, full_name: str = "Test Advokat", with_hours: bool = True) -> Actor:
    sp = register(client, "specialist", full_name=full_name, region=region)
    license_no = f"ADV-{uuid.uuid4().hex[:8].upper()}"
    h = sp.h
    r = client.patch(f"{API}/specialist/profile", headers=h, json={
        "bio": "Tajribali advokat", "license_number": license_no, "experience_years": 7, "university": "TDYU",
        "region": region,
    })
    assert r.status_code == 200, r.text
    assert client.put(f"{API}/specialist/categories", headers=h, json={"category_ids": [category]}).status_code == 200
    r = client.post(f"{API}/specialist/credentials", headers=h, json={"credential_type": "license", "title": "Litsenziya"})
    assert r.status_code == 201, r.text
    cred_id = r.json()["id"]
    r = client.post(f"{API}/specialist/services", headers=h, json={
        "name": "Video konsultatsiya", "duration_minutes": 45, "price": price, "format": "video"})
    assert r.status_code == 201, r.text
    sp.extra["service_id"] = r.json()["id"]
    if with_hours:
        slots = [{"day_of_week": d, "start_time": "08:00:00", "end_time": "20:00:00"} for d in range(7)]
        assert client.put(f"{API}/specialist/availability", headers=h, json={"slots": slots}).status_code == 200
    r = client.post(f"{API}/specialist/submit", headers=h)
    assert r.status_code == 200 and r.json()["verification_status"] == "pending", r.text
    r = client.patch(f"{API}/admin/credentials/{cred_id}", headers=admin.h, json={"verification_status": "verified"})
    assert r.status_code == 200, r.text
    r = client.post(f"{API}/admin/specialists/{sp.specialist_id}/decision", headers=admin.h, json={"decision": "approve"})
    assert r.status_code == 200 and r.json()["verification_status"] == "approved", r.text
    sp.extra["license"] = license_no
    return sp


def book(client: TestClient, user: Actor, sp: Actor, when: datetime | None = None, **extra):
    when = when or future_slot()
    return client.post(f"{API}/consultations", headers=user.h, json={
        "service_id": sp.extra["service_id"], "scheduled_at": when.isoformat(), "user_notes": "Muammo bor", **extra})


def paid_in_progress(client: TestClient, user: Actor, sp: Actor, when: datetime | None = None) -> str:
    """book -> accept -> pay -> start; returns consultation id."""
    cid = book(client, user, sp, when).json()["id"]
    assert client.post(f"{API}/consultations/{cid}/accept", headers=sp.h).status_code == 200
    assert client.post(f"{API}/consultations/{cid}/pay", headers=user.h, json={"provider": "mock"}).status_code == 200
    r = client.post(f"{API}/consultations/{cid}/start", headers=user.h)
    assert r.status_code == 200, r.text
    return cid
