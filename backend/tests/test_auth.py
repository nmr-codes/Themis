from app.core.security import hash_password, verify_password
from tests.helpers import API, PASSWORD, register, unique_email


def test_register_login_me(client):
    email = unique_email("alice")
    r = client.post(f"{API}/auth/register", json={"email": email.upper(), "password": PASSWORD, "full_name": "Alice A", "role": "client"})
    assert r.status_code == 201
    body = r.json()
    assert body["profile"]["role"] == "user"  # frontend "client" maps to DB role "user"
    assert body["profile"]["email"] == email  # normalised to lower case
    assert body["specialist_id"] is None

    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200
    token = r.json()["tokens"]["access_token"]
    r = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["profile"]["email"] == email


def test_register_validation_and_duplicates(client):
    actor = register(client)
    r = client.post(f"{API}/auth/register", json={"email": actor.email, "password": PASSWORD, "full_name": "X"})
    assert r.status_code == 409 and r.json()["code"] == "email_taken"
    for bad in ("short1", "onlyletters", "12345678"):
        r = client.post(f"{API}/auth/register", json={"email": unique_email("w"), "password": bad, "full_name": "X"})
        assert r.status_code == 422 and r.json()["code"] == "validation_error"
    # nobody can self-register as admin
    r = client.post(f"{API}/auth/register", json={"email": unique_email("a"), "password": PASSWORD, "full_name": "X", "role": "admin"})
    assert r.status_code == 422
    # specialists need a phone
    r = client.post(f"{API}/auth/register", json={"email": unique_email("s"), "password": PASSWORD, "full_name": "X", "role": "specialist"})
    assert r.status_code == 400 and r.json()["code"] == "phone_required"


def test_specialist_registration_creates_draft_profile(client):
    sp = register(client, "specialist")
    assert sp.specialist_id
    r = client.get(f"{API}/specialist/profile", headers=sp.h)
    assert r.status_code == 200 and r.json()["verification_status"] == "draft"


def test_login_failures_are_uniform(client):
    actor = register(client)
    wrong = client.post(f"{API}/auth/login", json={"email": actor.email, "password": "WrongPass123"})
    unknown = client.post(f"{API}/auth/login", json={"email": unique_email("none"), "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"] == unknown.json()["error"]


def test_auth_required_and_token_types(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    actor = register(client)
    # a refresh token must not work as an access token, and vice versa
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {actor.extra['refresh']}"}).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": actor.token}).status_code == 401
    r = client.post(f"{API}/auth/refresh", json={"refresh_token": actor.extra["refresh"]})
    assert r.status_code == 200
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200


def test_change_password_and_profile_update(client):
    actor = register(client)
    r = client.post(f"{API}/auth/change-password", headers=actor.h, json={"current_password": "nope12345", "new_password": "NewPass123"})
    assert r.status_code == 400
    r = client.post(f"{API}/auth/change-password", headers=actor.h, json={"current_password": PASSWORD, "new_password": "NewPass123"})
    assert r.status_code == 200
    assert client.post(f"{API}/auth/login", json={"email": actor.email, "password": PASSWORD}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": actor.email, "password": "NewPass123"}).status_code == 200

    r = client.patch(f"{API}/auth/me", headers=actor.h, json={"full_name": "Yangi Ism", "region": "samarkand", "preferred_language": "ru"})
    assert r.status_code == 200 and r.json()["full_name"] == "Yangi Ism" and r.json()["preferred_language"] == "ru"
    # role is not editable through the profile endpoint
    r = client.patch(f"{API}/auth/me", headers=actor.h, json={"role": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "user"


def test_password_hash_roundtrip():
    h = hash_password("Secret123")
    assert verify_password("Secret123", h) and not verify_password("secret123", h)
    assert not verify_password("x", "not-a-hash")
    assert hash_password("Secret123") != h  # salted
