from datetime import datetime, timedelta, timezone

from tests.helpers import (
    API,
    book,
    future_slot,
    login_admin,
    make_approved_specialist,
    paid_in_progress,
    register,
)


def _get(client, actor, cid):
    r = client.get(f"{API}/consultations/{cid}", headers=actor.h)
    assert r.status_code == 200, r.text
    return r.json()


def test_booking_validation(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)

    r = book(client, user, sp)
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["status"] == "pending" and c["specialist"]["id"] == sp.specialist_id
    assert c["transaction"]["status"] == "pending"
    assert c["transaction"]["amount"] == 100_000
    assert c["transaction"]["platform_fee"] == 15_000 and c["transaction"]["specialist_amount"] == 85_000
    assert c["client"]["user_id"] == user.user_id

    # same slot is taken; an overlapping slot (30 min later, session is 45 min) is taken too
    assert book(client, register(client), sp).status_code == 409
    r = book(client, register(client), sp, future_slot(hour=10, minute=30))
    assert r.status_code == 409 and r.json()["code"] == "slot_taken"
    # back-to-back is fine
    assert book(client, register(client), sp, future_slot(hour=10, minute=45)).status_code == 201

    # too soon / too far / outside working hours / unknown service / mismatched specialist
    soon = datetime.now(timezone.utc) + timedelta(minutes=5)
    assert book(client, user, sp, soon).json()["code"] == "too_soon"
    assert book(client, user, sp, future_slot(days=200)).json()["code"] == "too_far"
    assert book(client, user, sp, future_slot(hour=22)).json()["code"] == "outside_working_hours"
    r = client.post(f"{API}/consultations", headers=user.h, json={"service_id": "nope", "scheduled_at": future_slot().isoformat()})
    assert r.status_code == 404
    other = make_approved_specialist(client, admin)
    r = book(client, user, sp, future_slot(hour=15), specialist_id=other.specialist_id)
    assert r.status_code == 400 and r.json()["code"] == "service_mismatch"
    # naive timestamps are rejected rather than guessed
    r = client.post(f"{API}/consultations", headers=user.h, json={"service_id": sp.extra["service_id"], "scheduled_at": "2030-01-01T10:00:00"})
    assert r.status_code == 422

    # specialists cannot book themselves, anonymous cannot book
    assert book(client, sp, sp, future_slot(hour=16)).status_code == 403
    r = client.post(f"{API}/consultations", json={"service_id": sp.extra["service_id"], "scheduled_at": future_slot().isoformat()})
    assert r.status_code == 401


def test_happy_path_escrow_review_and_rating(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin, price=180_000)
    user = register(client, full_name="Dilshod Aliyev")
    cid = book(client, user, sp).json()["id"]

    # only the owning specialist can accept; client cannot; strangers see 404
    assert client.post(f"{API}/consultations/{cid}/accept", headers=user.h).status_code == 403
    assert client.post(f"{API}/consultations/{cid}/accept", headers=register(client).h).status_code == 404
    r = client.post(f"{API}/consultations/{cid}/accept", headers=sp.h)
    assert r.status_code == 200 and r.json()["status"] == "scheduled"
    assert r.json()["meeting_link"].startswith("https://meet.jit.si/")

    # cannot start before payment
    r = client.post(f"{API}/consultations/{cid}/start", headers=user.h)
    assert r.status_code == 402 and r.json()["code"] == "payment_required"

    # only the client pays, only once
    assert client.post(f"{API}/consultations/{cid}/pay", headers=sp.h, json={}).status_code == 403
    r = client.post(f"{API}/consultations/{cid}/pay", headers=user.h, json={"provider": "payme"})
    assert r.status_code == 200 and r.json()["status"] == "held" and r.json()["payment_id"].startswith("mock_")
    assert client.post(f"{API}/consultations/{cid}/pay", headers=user.h, json={}).status_code == 409

    assert client.post(f"{API}/consultations/{cid}/start", headers=user.h).json()["status"] == "in_progress"
    # client cannot complete; specialist can
    assert client.post(f"{API}/consultations/{cid}/complete", headers=user.h, json={}).status_code == 403
    # no review before completion
    assert client.post(f"{API}/consultations/{cid}/review", headers=user.h, json={"rating": 5}).status_code == 409
    r = client.post(f"{API}/consultations/{cid}/complete", headers=sp.h, json={"specialist_notes": "Hal qilindi"})
    assert r.status_code == 200 and r.json()["status"] == "completed"
    assert r.json()["transaction"]["status"] == "completed"

    earnings = client.get(f"{API}/specialist/earnings", headers=sp.h).json()
    assert earnings["gross_released"] == 180_000 and earnings["platform_fees"] == 27_000 and earnings["net_released"] == 153_000
    dash = client.get(f"{API}/specialist/dashboard", headers=sp.h).json()
    assert dash["consultation_count"] == 1 and dash["completed"] == 1 and dash["net_earnings"] == 153_000

    # review: one per consultation, 1..5, only the client, rating recomputed
    assert client.post(f"{API}/consultations/{cid}/review", headers=user.h, json={"rating": 6}).status_code == 422
    assert client.post(f"{API}/consultations/{cid}/review", headers=sp.h, json={"rating": 5}).status_code == 403
    r = client.post(f"{API}/consultations/{cid}/review", headers=user.h, json={"rating": 4, "comment": "Yaxshi"})
    assert r.status_code == 201 and r.json()["reviewer_name"] == "Dilshod A."  # last name abbreviated
    assert client.post(f"{API}/consultations/{cid}/review", headers=user.h, json={"rating": 5}).status_code == 409
    pub = client.get(f"{API}/specialists/{sp.specialist_id}").json()
    assert pub["rating_avg"] == 4.0 and pub["rating_count"] == 1 and pub["consultation_count"] == 1

    # specialist replies once
    review_id = r.json()["id"]
    r = client.post(f"{API}/reviews/{review_id}/reply", headers=sp.h, json={"reply": "Rahmat!"})
    assert r.status_code == 200 and r.json()["specialist_reply"] == "Rahmat!"
    assert client.post(f"{API}/reviews/{review_id}/reply", headers=sp.h, json={"reply": "Yana"}).status_code == 409
    assert client.post(f"{API}/reviews/{review_id}/reply", headers=user.h, json={"reply": "x"}).status_code == 403

    # admin removes the review: rating falls back to zero
    r = client.patch(f"{API}/admin/reviews/{review_id}", headers=admin.h, json={"status": "removed"})
    assert r.status_code == 200
    pub = client.get(f"{API}/specialists/{sp.specialist_id}").json()
    assert pub["rating_avg"] == 0 and pub["rating_count"] == 0
    assert client.get(f"{API}/specialists/{sp.specialist_id}/reviews").json()["total"] == 0

    # the specialist was notified along the way
    types = {n["type"] for n in client.get(f"{API}/notifications", headers=sp.h).json()["items"]}
    assert {"consultation_requested", "payment_held", "review_received"} <= types


def test_listing_is_role_scoped(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    a, b = register(client), register(client)
    cid = book(client, a, sp).json()["id"]

    mine = client.get(f"{API}/consultations", headers=a.h).json()
    assert [c["id"] for c in mine["items"]] == [cid]
    assert client.get(f"{API}/consultations", headers=b.h).json()["total"] == 0
    assert [c["id"] for c in client.get(f"{API}/consultations", headers=sp.h).json()["items"]] == [cid]
    assert client.get(f"{API}/consultations", headers=sp.h, params={"status": "completed,cancelled"}).json()["total"] == 0
    assert client.get(f"{API}/consultations", headers=admin.h).json()["total"] >= 1
    assert client.get(f"{API}/consultations/{cid}", headers=b.h).status_code == 404


def test_cancellation_and_refund_rules(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)

    # unpaid pending request: client cancels, nothing to refund
    cid = book(client, user, sp, future_slot(days=4)).json()["id"]
    r = client.post(f"{API}/consultations/{cid}/cancel", headers=user.h, json={"reason": "O'zgardi"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled" and r.json()["transaction"]["status"] == "pending"
    assert client.post(f"{API}/consultations/{cid}/cancel", headers=user.h, json={}).status_code == 409
    # the freed slot can be booked again
    assert book(client, user, sp, future_slot(days=4)).status_code == 201

    # specialist rejection needs a reason; paid money is refunded in full
    cid = book(client, user, sp, future_slot(days=5)).json()["id"]
    client.post(f"{API}/consultations/{cid}/pay", headers=user.h, json={})
    assert client.post(f"{API}/consultations/{cid}/reject", headers=sp.h, json={}).status_code == 422
    assert client.post(f"{API}/consultations/{cid}/reject", headers=user.h, json={"reason": "x"}).status_code == 403
    r = client.post(f"{API}/consultations/{cid}/reject", headers=sp.h, json={"reason": "Band"})
    assert r.status_code == 200 and r.json()["transaction"]["status"] == "refunded"

    # early client cancellation of a paid, scheduled session: full refund
    cid = book(client, user, sp, future_slot(days=6)).json()["id"]
    client.post(f"{API}/consultations/{cid}/accept", headers=sp.h)
    client.post(f"{API}/consultations/{cid}/pay", headers=user.h, json={})
    r = client.post(f"{API}/consultations/{cid}/cancel", headers=user.h, json={})
    assert r.json()["transaction"]["status"] == "refunded"

    # a started session cannot be cancelled
    cid = paid_in_progress(client, user, sp, future_slot(days=7))
    r = client.post(f"{API}/consultations/{cid}/cancel", headers=user.h, json={})
    assert r.status_code == 409 and r.json()["code"] == "invalid_state"


def test_late_cancellation_goes_to_admin_refund(client):
    """A client cancelling inside the free-cancellation window needs an admin to release the refund."""
    from app.db.session import SessionLocal
    from app.models import Consultation

    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)
    cid = book(client, user, sp, future_slot(days=8)).json()["id"]
    client.post(f"{API}/consultations/{cid}/accept", headers=sp.h)
    client.post(f"{API}/consultations/{cid}/pay", headers=user.h, json={})
    with SessionLocal() as db:  # move the session to 1 hour from now (inside the 2h window)
        db.get(Consultation, cid).scheduled_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()

    r = client.post(f"{API}/consultations/{cid}/cancel", headers=user.h, json={"reason": "Kechikdim"})
    assert r.status_code == 200 and r.json()["transaction"]["status"] == "refund_pending"
    tx_id = r.json()["transaction"]["id"]

    assert client.post(f"{API}/admin/transactions/{tx_id}/refund", headers=user.h).status_code == 403
    r = client.post(f"{API}/admin/transactions/{tx_id}/refund", headers=admin.h)
    assert r.status_code == 200 and r.json()["status"] == "refunded"
    assert client.post(f"{API}/admin/transactions/{tx_id}/refund", headers=admin.h).status_code == 409
    assert client.get(f"{API}/admin/audit-logs", headers=admin.h, params={"action": "transaction.refund"}).json()["total"] >= 1


def test_dispute_resolution(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin, price=200_000)
    user = register(client)

    cid = paid_in_progress(client, user, sp)
    assert client.post(f"{API}/consultations/{cid}/dispute", headers=sp.h, json={"reason": "x"}).status_code == 403
    assert client.post(f"{API}/consultations/{cid}/dispute", headers=user.h, json={}).status_code == 422
    r = client.post(f"{API}/consultations/{cid}/dispute", headers=user.h, json={"reason": "Advokat kelmadi"})
    assert r.status_code == 200 and r.json()["status"] == "disputed" and r.json()["transaction"]["status"] == "disputed"

    # only admins resolve; the outcome moves the money
    assert client.post(f"{API}/admin/consultations/{cid}/resolve", headers=user.h, json={"outcome": "refund"}).status_code == 403
    r = client.post(f"{API}/admin/consultations/{cid}/resolve", headers=admin.h, json={"outcome": "refund", "notes": "Asosli"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled" and r.json()["transaction"]["status"] == "refunded"
    assert client.post(f"{API}/admin/consultations/{cid}/resolve", headers=admin.h, json={"outcome": "refund"}).status_code == 409

    cid = paid_in_progress(client, user, sp, future_slot(days=9))
    client.post(f"{API}/consultations/{cid}/dispute", headers=user.h, json={"reason": "Sifat past"})
    r = client.post(f"{API}/admin/consultations/{cid}/resolve", headers=admin.h, json={"outcome": "release"})
    assert r.json()["status"] == "completed" and r.json()["transaction"]["status"] == "completed"
    assert client.get(f"{API}/specialist/dashboard", headers=sp.h).json()["consultation_count"] == 1


def test_chat_rest_rules(client):
    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)
    stranger = register(client)
    cid = book(client, user, sp).json()["id"]

    # chat opens once the specialist accepted
    r = client.post(f"{API}/consultations/{cid}/messages", headers=user.h, json={"content": "Salom"})
    assert r.status_code == 409 and r.json()["code"] == "chat_closed"
    client.post(f"{API}/consultations/{cid}/accept", headers=sp.h)

    assert client.post(f"{API}/consultations/{cid}/messages", headers=user.h, json={"content": "   "}).status_code == 422
    assert client.post(f"{API}/consultations/{cid}/messages", headers=user.h, json={"attachment_url": "javascript:alert(1)"}).status_code == 422
    assert client.post(f"{API}/consultations/{cid}/messages", headers=user.h, json={"content": "Salom"}).status_code == 201
    r = client.post(f"{API}/consultations/{cid}/messages", headers=sp.h, json={"content": "Assalomu alaykum", "attachment_url": "https://example.com/f.pdf", "attachment_name": "f.pdf"})
    assert r.status_code == 201

    history = client.get(f"{API}/consultations/{cid}/messages", headers=sp.h).json()
    assert [m["content"] for m in history["items"]] == ["Salom", "Assalomu alaykum"]
    # strangers get 404; admins may not read private conversations
    assert client.get(f"{API}/consultations/{cid}/messages", headers=stranger.h).status_code == 404
    assert client.post(f"{API}/consultations/{cid}/messages", headers=stranger.h, json={"content": "x"}).status_code == 404
    assert client.get(f"{API}/consultations/{cid}/messages", headers=admin.h).status_code == 403

    # read receipts only touch the other party's messages
    assert client.post(f"{API}/consultations/{cid}/messages/read", headers=sp.h).status_code == 200
    flags = {m["content"]: m["is_read"] for m in client.get(f"{API}/consultations/{cid}/messages", headers=user.h).json()["items"]}
    assert flags == {"Salom": True, "Assalomu alaykum": False}


def test_chat_websocket(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    admin = login_admin(client)
    sp = make_approved_specialist(client, admin)
    user = register(client)
    outsider = register(client)
    cid = book(client, user, sp).json()["id"]
    client.post(f"{API}/consultations/{cid}/accept", headers=sp.h)

    url = f"{API}/ws/consultations/{cid}/chat"
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"{url}?token=garbage"):
            pass
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"{url}?token={outsider.token}"):
            pass

    with client.websocket_connect(f"{url}?token={user.token}") as ws_user, client.websocket_connect(f"{url}?token={sp.token}") as ws_sp:
        ws_user.send_json({"content": "Salom, advokat"})
        got_user, got_sp = ws_user.receive_json(), ws_sp.receive_json()
        assert got_user["type"] == got_sp["type"] == "message"
        assert got_sp["message"]["content"] == "Salom, advokat" and got_sp["message"]["sender_id"] == user.user_id

        ws_sp.send_json({"content": ""})  # invalid payload is rejected without closing the socket
        assert ws_sp.receive_json()["type"] == "error"

        # a REST post is delivered to live sockets as well
        client.post(f"{API}/consultations/{cid}/messages", headers=sp.h, json={"content": "REST orqali"})
        assert ws_user.receive_json()["message"]["content"] == "REST orqali"

    saved = client.get(f"{API}/consultations/{cid}/messages", headers=user.h).json()["items"]
    assert [m["content"] for m in saved] == ["Salom, advokat", "REST orqali"]
