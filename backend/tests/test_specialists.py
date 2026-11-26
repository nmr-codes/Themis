from tests.helpers import API, login_admin, make_approved_specialist, register


def test_onboarding_gate_and_admin_approval(client):
    admin = login_admin(client)
    sp = register(client, "specialist")
    h = sp.h

    # incomplete profile cannot be submitted
    r = client.post(f"{API}/specialist/submit", headers=h)
    assert r.status_code == 400 and r.json()["code"] == "incomplete_profile"
    assert "license_number" in r.json()["error"]

    client.patch(f"{API}/specialist/profile", headers=h, json={"bio": "Bio", "license_number": " adv-9001 ", "region": "samarkand"})
    client.put(f"{API}/specialist/categories", headers=h, json={"category_ids": ["family"]})
    cred = client.post(f"{API}/specialist/credentials", headers=h, json={"credential_type": "license", "title": "L"}).json()
    client.post(f"{API}/specialist/services", headers=h, json={"name": "S", "duration_minutes": 30, "price": 50000})
    r = client.post(f"{API}/specialist/submit", headers=h)
    assert r.status_code == 200 and r.json()["verification_status"] == "pending"
    assert r.json()["license_number"] == "ADV-9001"  # normalised

    # pending specialists are invisible to the public
    assert client.get(f"{API}/specialists/{sp.specialist_id}").status_code == 404
    # cannot go online or be approved before the license is verified
    assert client.patch(f"{API}/specialist/online", headers=h, json={"is_online": True}).status_code == 409
    r = client.post(f"{API}/admin/specialists/{sp.specialist_id}/decision", headers=admin.h, json={"decision": "approve"})
    assert r.status_code == 409 and r.json()["code"] == "license_not_verified"

    # reject needs notes
    r = client.post(f"{API}/admin/specialists/{sp.specialist_id}/decision", headers=admin.h, json={"decision": "reject"})
    assert r.status_code == 422
    r = client.post(f"{API}/admin/specialists/{sp.specialist_id}/decision", headers=admin.h,
                    json={"decision": "request_revision", "notes": "Diplom skanerini yuklang"})
    assert r.status_code == 200 and r.json()["verification_status"] == "revision_needed"
    assert r.json()["admin_notes"] == "Diplom skanerini yuklang"

    # the specialist fixes things and resubmits; admin verifies the license and approves
    assert client.post(f"{API}/specialist/submit", headers=h).status_code == 200
    assert client.patch(f"{API}/admin/credentials/{cred['id']}", headers=admin.h, json={"verification_status": "verified"}).status_code == 200
    r = client.post(f"{API}/admin/specialists/{sp.specialist_id}/decision", headers=admin.h, json={"decision": "approve"})
    assert r.status_code == 200
    assert client.get(f"{API}/specialists/{sp.specialist_id}").status_code == 200
    assert client.patch(f"{API}/specialist/online", headers=h, json={"is_online": True}).json()["is_online"] is True

    # approved: license fields locked, license credential cannot be deleted
    r = client.patch(f"{API}/specialist/profile", headers=h, json={"license_number": "ADV-0001"})
    assert r.status_code == 409 and r.json()["code"] == "profile_locked"
    assert client.delete(f"{API}/specialist/credentials/{cred['id']}", headers=h).status_code == 409

    # suspending takes them offline and hides them
    r = client.post(f"{API}/admin/specialists/{sp.specialist_id}/decision", headers=admin.h, json={"decision": "suspend", "notes": "Shikoyatlar"})
    assert r.status_code == 200 and r.json()["is_online"] is False
    assert client.get(f"{API}/specialists/{sp.specialist_id}").status_code == 404

    # every decision was audited
    logs = client.get(f"{API}/admin/audit-logs", headers=admin.h, params={"action": "specialist.suspend"}).json()
    assert logs["total"] >= 1


def test_public_catalog_filters_and_privacy(client):
    admin = login_admin(client)
    cheap = make_approved_specialist(client, admin, category="tax", region="bukhara", price=40_000, full_name="Zebra Soliqchi")
    dear = make_approved_specialist(client, admin, category="tax", region="bukhara", price=400_000, full_name="Zebra Qimmat")
    other = make_approved_specialist(client, admin, category="family", region="fergana", full_name="Boshqa Oila")

    r = client.get(f"{API}/specialists", params={"category": "tax", "region": "bukhara"})
    assert r.status_code == 200
    ids = [s["id"] for s in r.json()["items"]]
    assert cheap.specialist_id in ids and dear.specialist_id in ids and other.specialist_id not in ids

    ids = [s["id"] for s in client.get(f"{API}/specialists", params={"category": "tax", "region": "bukhara", "sort": "price_asc"}).json()["items"]]
    assert ids.index(cheap.specialist_id) < ids.index(dear.specialist_id)
    ids = [s["id"] for s in client.get(f"{API}/specialists", params={"category": "tax", "region": "bukhara", "sort": "price_desc"}).json()["items"]]
    assert ids.index(dear.specialist_id) < ids.index(cheap.specialist_id)

    r = client.get(f"{API}/specialists", params={"category": "tax", "region": "bukhara", "max_price": 50_000})
    assert [s["id"] for s in r.json()["items"]] == [cheap.specialist_id]

    r = client.get(f"{API}/specialists", params={"q": "zebra soliq"})
    assert [s["id"] for s in r.json()["items"]] == [cheap.specialist_id]
    # LIKE wildcards in user input are literal, not patterns
    assert client.get(f"{API}/specialists", params={"q": "%"}).json()["total"] == 0
    # license numbers are searchable
    assert client.get(f"{API}/specialists", params={"q": cheap.extra["license"].lower()}).json()["total"] == 1

    assert client.get(f"{API}/specialists", params={"is_online": True, "region": "bukhara"}).json()["total"] == 0
    assert client.get(f"{API}/specialists", params={"page_size": 1}).json()["page_size"] == 1
    assert client.get(f"{API}/specialists", params={"page_size": 5000}).json()["page_size"] == 100

    detail = client.get(f"{API}/specialists/{cheap.specialist_id}").json()
    assert "phone" not in detail and "email" not in detail and "admin_notes" not in detail
    assert [c["credential_type"] for c in detail["credentials"]] == ["license"]
    assert detail["services"][0]["price"] == 40_000
    assert len(detail["availability"]) == 7

    assert client.get(f"{API}/specialists/does-not-exist").status_code == 404


def test_service_management_and_availability_rules(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    h = sp.h

    r = client.post(f"{API}/specialist/services", headers=h, json={"name": "Yozma", "duration_minutes": 20, "price": 0})
    assert r.status_code == 422
    svc = client.post(f"{API}/specialist/services", headers=h, json={"name": "Yozma", "duration_minutes": 20, "price": 30000, "format": "written"}).json()
    r = client.patch(f"{API}/specialist/services/{svc['id']}", headers=h, json={"price": 35000, "is_active": False})
    assert r.status_code == 200 and r.json()["price"] == 35000
    # inactive services are hidden publicly
    public = client.get(f"{API}/specialists/{sp.specialist_id}").json()["services"]
    assert svc["id"] not in [s["id"] for s in public]
    # never-booked services are hard-deleted
    assert client.delete(f"{API}/specialist/services/{svc['id']}", headers=h).json() == {"deleted": True, "deactivated": False}
    # another specialist cannot touch it
    other = make_approved_specialist(client, admin)
    assert client.patch(f"{API}/specialist/services/{sp.extra['service_id']}", headers=other.h, json={"price": 1}).status_code == 404

    overlap = {"slots": [
        {"day_of_week": 1, "start_time": "09:00:00", "end_time": "12:00:00"},
        {"day_of_week": 1, "start_time": "11:00:00", "end_time": "14:00:00"},
    ]}
    assert client.put(f"{API}/specialist/availability", headers=h, json=overlap).status_code == 422
    backwards = {"slots": [{"day_of_week": 1, "start_time": "12:00:00", "end_time": "09:00:00"}]}
    assert client.put(f"{API}/specialist/availability", headers=h, json=backwards).status_code == 422
    ok = {"slots": [{"day_of_week": 2, "start_time": "09:00:00", "end_time": "12:00:00"}]}
    r = client.put(f"{API}/specialist/availability", headers=h, json=ok)
    assert r.status_code == 200 and len(r.json()) == 1


def test_role_boundaries(client):
    admin = login_admin(client)
    user = register(client)
    sp = make_approved_specialist(client, admin)
    assert client.get(f"{API}/specialist/profile", headers=user.h).status_code == 403
    assert client.get(f"{API}/admin/stats", headers=user.h).status_code == 403
    assert client.get(f"{API}/admin/stats", headers=sp.h).status_code == 403
    assert client.get(f"{API}/admin/stats").status_code == 401
    assert client.get(f"{API}/admin/stats", headers=admin.h).status_code == 200
