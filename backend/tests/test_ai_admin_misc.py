from app.services import ai as ai_service
from app.services.common import compute_fee
from app.services.triage import classify, normalize
from tests.helpers import API, PASSWORD, book, login_admin, make_approved_specialist, register, unique_email


# ----------------------------------------------------------------- triage
def test_triage_classification_matches_the_ts_engine():
    assert classify("Ish beruvchim 3 oydan beri maoshimni bermayapti, ishdan bo'shatish bilan tahdid qilmoqda")[0] == "labor"
    assert classify("Nikohdan ajralish va aliment undirish kerak")[0] == "family"
    assert classify("Ijara shartnomasi bo'yicha uy egasi depozitni qaytarmayapti")[0] == "housing"
    assert classify("") == ("civil", 0)
    assert normalize("O‘zbekiston  ‘test’") == "o'zbekiston 'test'"  # okina / curly quotes unified


def test_fee_rounding_never_loses_a_sum():
    for amount in (1, 7, 70_000, 99_999, 123_457):
        fee, net = compute_fee(amount, 15)
        assert fee + net == amount and fee >= 0
    assert compute_fee(100_000, 15) == (15_000, 85_000)
    assert compute_fee(10, 15) == (2, 8)  # 1.5 rounds half up


# --------------------------------------------------------------------- AI
def test_ai_chat_anonymous_and_contract_shape(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin, category="labor", region="khorezm", full_name="Mehnat Advokati")
    r = client.post(f"{API}/ai/chat", json={"message": "Ish beruvchim 3 oydan beri maoshimni bermayapti", "region": "khorezm"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["engine"] == "rules" and data["persisted"] is False and data["conversation_id"].startswith("conv-")
    resp = data["response"]
    assert resp["category"] == "labor" and "Mehnat kodeksiga binoan" in resp["content"]
    assert resp["needs_specialist"] is True and resp["sources"] and resp["structured_sections"]["action_steps"]
    # real approved specialists are recommended; the same-region one ranks first
    assert resp["recommended_specialists"][0]["id"] == sp.specialist_id
    assert "phone" not in resp["recommended_specialists"][0]

    assert client.post(f"{API}/ai/chat", json={"message": ""}).status_code == 422
    r = client.post(f"{API}/ai/chat", json={"message": "   "})
    assert r.status_code == 400 and r.json()["code"] == "empty_message"
    assert client.post(f"{API}/ai/chat", json={"message": "x" * 4001}).status_code == 422


def test_ai_conversations_persist_per_user(client):
    user, other = register(client), register(client)
    r = client.post(f"{API}/ai/chat", headers=user.h, json={"message": "Nikohdan ajralish va aliment haqida maslahat kerak"})
    data = r.json()
    assert data["persisted"] is True and data["response"]["category"] == "family"
    conv_id = data["conversation_id"]

    # a follow-up is appended to the same conversation
    r = client.post(f"{API}/ai/chat", headers=user.h, json={"message": "Aliment miqdori qancha?", "conversation_id": conv_id})
    assert r.json()["conversation_id"] == conv_id
    detail = client.get(f"{API}/ai/conversations/{conv_id}", headers=user.h).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["legal_category_id"] == "family" and detail["title"].startswith("Nikohdan")

    # another user's conversation id is never reused or readable
    assert client.get(f"{API}/ai/conversations/{conv_id}", headers=other.h).status_code == 404
    r = client.post(f"{API}/ai/chat", headers=other.h, json={"message": "Salom", "conversation_id": conv_id})
    assert r.json()["conversation_id"] != conv_id

    assert client.get(f"{API}/ai/conversations", headers=user.h).json()["total"] == 1
    r = client.patch(f"{API}/ai/conversations/{conv_id}", headers=user.h, json={"title": "Aliment", "status": "closed"})
    assert r.json()["title"] == "Aliment" and r.json()["status"] == "closed"
    assert client.delete(f"{API}/ai/conversations/{conv_id}", headers=user.h).status_code == 200
    assert client.get(f"{API}/ai/conversations/{conv_id}", headers=user.h).status_code == 404


def test_openai_failure_falls_back_to_rules(client, monkeypatch):
    import httpx

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-real-looking-key")

    def boom(*a, **k):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(ai_service.httpx, "post", boom)
    r = client.post(f"{API}/ai/chat", json={"message": "Soliq inspeksiyasi jarima soldi, deklaratsiya"})
    assert r.status_code == 200 and r.json()["engine"] == "rules"


def test_openai_result_is_validated(client, monkeypatch):
    import json as _json

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-real-looking-key")

    class FakeResp:
        def __init__(self, content):
            self._c = content

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": self._c}}]}

    good = _json.dumps({"content": "Javob", "category": "tax", "sources": [{"title": "Soliq Kodeksi", "article": "1-modda"}], "needs_specialist": False})
    monkeypatch.setattr(ai_service.httpx, "post", lambda *a, **k: FakeResp(good))
    r = client.post(f"{API}/ai/chat", json={"message": "Savol"}).json()
    assert r["engine"] == "openai" and r["response"]["category"] == "tax" and r["response"]["needs_specialist"] is False

    # a hallucinated category is rejected and the rule engine answers instead
    bad = _json.dumps({"content": "Javob", "category": "astrology"})
    monkeypatch.setattr(ai_service.httpx, "post", lambda *a, **k: FakeResp(bad))
    assert client.post(f"{API}/ai/chat", json={"message": "Savol"}).json()["engine"] == "rules"
    monkeypatch.setattr(ai_service.httpx, "post", lambda *a, **k: FakeResp("not json"))
    assert client.post(f"{API}/ai/chat", json={"message": "Savol"}).json()["engine"] == "rules"


# -------------------------------------------------------------- reference
def test_reference_data(client):
    cats = client.get(f"{API}/categories").json()
    assert [c["id"] for c in cats][:3] == ["labor", "family", "civil"] and len(cats) == 10
    assert len(client.get(f"{API}/regions").json()) == 14
    assert client.get(f"{API}/days").json()[0]["name_uz"] == "Yakshanba"
    assert client.get("/health").json()["status"] == "ok"


# ------------------------------------------------------------------ admin
def test_admin_user_management(client):
    admin = login_admin(client)
    victim = register(client, full_name="Ban Qilinadigan")

    users = client.get(f"{API}/admin/users", headers=admin.h, params={"q": victim.email}).json()
    assert users["total"] == 1 and users["items"][0]["role"] == "user"

    # admins cannot lock themselves out or change their own role
    assert client.patch(f"{API}/admin/users/{admin.user_id}", headers=admin.h, json={"is_active": False}).status_code == 400
    # a user without a specialist profile cannot be promoted to specialist
    assert client.patch(f"{API}/admin/users/{victim.user_id}", headers=admin.h, json={"role": "specialist"}).status_code == 409
    assert client.patch(f"{API}/admin/users/{victim.user_id}", headers=admin.h, json={}).status_code == 422

    r = client.patch(f"{API}/admin/users/{victim.user_id}", headers=admin.h, json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    # deactivation takes effect immediately for login AND for tokens already issued
    assert client.post(f"{API}/auth/login", json={"email": victim.email, "password": PASSWORD}).status_code == 403
    assert client.get(f"{API}/auth/me", headers=victim.h).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": victim.extra["refresh"]}).status_code == 401
    client.patch(f"{API}/admin/users/{victim.user_id}", headers=admin.h, json={"is_active": True})
    assert client.get(f"{API}/auth/me", headers=victim.h).status_code == 200


def test_admin_stats_and_queues(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)
    book(client, user, sp)
    s = client.get(f"{API}/admin/stats", headers=admin.h).json()
    assert s["specialists_by_status"]["approved"] >= 1
    assert s["consultations_by_status"]["pending"] >= 1
    assert s["money"]["commission_percent"] == 15
    assert set(s["queues"]) == {"pending_verifications", "pending_credentials", "open_complaints", "disputed_consultations", "flagged_reviews"}
    listed = client.get(f"{API}/admin/specialists", headers=admin.h, params={"status": "approved", "q": sp.extra["license"]}).json()
    assert [x["id"] for x in listed["items"]] == [sp.specialist_id]
    assert listed["items"][0]["email"] == sp.email  # admins see contact data
    assert client.get(f"{API}/admin/transactions", headers=admin.h, params={"status": "pending"}).status_code == 200


# --------------------------------------------------- complaints/notifications
def test_complaints_flow(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user, outsider = register(client), register(client)
    cid = book(client, user, sp).json()["id"]

    assert client.post(f"{API}/complaints", headers=user.h, json={"type": "consultation", "description": "Muammo"}).status_code == 400
    r = client.post(f"{API}/complaints", headers=outsider.h, json={"type": "consultation", "consultation_id": cid, "description": "Muammo"})
    assert r.status_code == 404  # not a participant
    assert client.post(f"{API}/complaints", headers=user.h, json={"type": "user", "reported_user_id": user.user_id, "description": "x"}).status_code == 400

    r = client.post(f"{API}/complaints", headers=user.h, json={"type": "consultation", "consultation_id": cid, "description": "Advokat javob bermayapti"})
    assert r.status_code == 201 and r.json()["status"] == "open"
    complaint_id = r.json()["id"]
    assert client.get(f"{API}/complaints", headers=user.h).json()["total"] == 1
    assert client.get(f"{API}/complaints", headers=outsider.h).json()["total"] == 0
    assert client.get(f"{API}/admin/complaints", headers=user.h).status_code == 403

    r = client.patch(f"{API}/admin/complaints/{complaint_id}", headers=admin.h, json={"status": "resolved", "admin_notes": "Hal qilindi"})
    assert r.status_code == 200 and r.json()["status"] == "resolved"
    assert client.patch(f"{API}/admin/complaints/{complaint_id}", headers=admin.h, json={}).status_code == 422
    types = [n["type"] for n in client.get(f"{API}/notifications", headers=user.h).json()["items"]]
    assert "complaint_resolved" in types


def test_notifications_are_private_and_markable(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)
    book(client, user, sp)

    assert client.get(f"{API}/notifications/unread-count", headers=sp.h).json()["unread"] >= 1
    items = client.get(f"{API}/notifications", headers=sp.h, params={"unread_only": True}).json()["items"]
    nid = items[0]["id"]
    assert client.post(f"{API}/notifications/{nid}/read", headers=user.h).status_code == 404  # not theirs
    assert client.post(f"{API}/notifications/{nid}/read", headers=sp.h).json()["is_read"] is True
    assert client.post(f"{API}/notifications/read-all", headers=sp.h).status_code == 200
    assert client.get(f"{API}/notifications/unread-count", headers=sp.h).json()["unread"] == 0


def test_error_shape_and_unknown_routes(client):
    r = client.get(f"{API}/nope")
    assert r.status_code == 404 and set(r.json()) == {"error", "code"}
    r = client.post(f"{API}/auth/login", json={"email": "not-an-email", "password": "x"})
    assert r.status_code == 422 and r.json()["details"][0]["field"] == "email"
    assert client.post(f"{API}/auth/login", content="{bad json", headers={"Content-Type": "application/json"}).status_code == 422
    assert unique_email("x").endswith("@themis-tests.com")
