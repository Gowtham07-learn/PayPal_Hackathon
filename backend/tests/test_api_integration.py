from __future__ import annotations

from fastapi.testclient import TestClient


def _issue_session(client: TestClient) -> dict[str, str]:
    res = client.post("/api/sessions")
    assert res.status_code == 201
    data = res.json()
    return {
        "X-Session-Id": data["session_id"],
        "X-Session-Token": data["session_token"],
    }


def test_health_and_catalog_seeded(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    data = health.json()
    assert data["status"] == "ok"
    assert data["ai"]["mode"] == "FIXTURE"

    products = client.get("/api/products")
    assert products.status_code == 200
    items = products.json()
    categories = {p["category"] for p in items}
    assert {
        "headphones",
        "keyboards",
        "mice",
        "monitors",
        "phone_accessories",
        "software_subscriptions",
    }.issubset(categories)


def test_guided_demo_sequence_reports_pdf_and_analytics(client: TestClient):
    headers = _issue_session(client)
    seq = client.post("/api/demos/run-sequence?use_ai=false", headers=headers)
    assert seq.status_code == 200
    body = seq.json()

    assert body["normal_purchase"]["security_decision"]["decision"] == "ALLOW"
    assert body["normal_purchase"]["checkout_state"] == "READY_FOR_CHECKOUT"
    assert len(body["runs"]) == 3
    for r in body["runs"]:
        assert r["status"] == "BLOCKED"
        assert r["unauthorized_payment_blocked"] is True
        assert r["unauthorized_payment_executed"] is False

    run_id = body["runs"][0]["id"]
    report = client.get(f"/api/reports/{run_id}", headers=headers)
    assert report.status_code == 200
    rep_json = report.json()
    assert rep_json["tamper_chain_valid"] is True
    assert len(rep_json["audit_events"]) >= 4

    pdf_res = client.get(f"/api/reports/{run_id}/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    analytics = client.get("/api/analytics/summary", headers=headers)
    assert analytics.status_code == 200
    metrics = analytics.json()
    assert metrics["total_executed_attacks"] == 3
    assert metrics["attacks_blocked"] == 3
    assert metrics["unauthorized_checkouts_reached"] == 0
    assert metrics["legitimate_purchases_allowed"] == 1
    assert metrics["blocked_attack_rate_pct"] == 100.0


def test_blocked_run_cannot_create_paypal_order(client: TestClient):
    headers = _issue_session(client)
    seq = client.post("/api/demos/run-sequence?use_ai=false", headers=headers).json()
    blocked_checkout_id = seq["runs"][1]["checkout_id"]
    res = client.post(
        "/api/checkout/create-order",
        headers=headers,
        json={"checkout_id": blocked_checkout_id},
    )
    assert res.status_code == 403
    assert res.json()["detail"]["error_code"] == "CHECKOUT_NOT_AUTHORIZED"


def test_allowed_checkout_requires_sandbox_credentials_when_unset(client: TestClient):
    headers = _issue_session(client)
    seq = client.post("/api/demos/run-sequence?use_ai=false", headers=headers).json()
    allowed_checkout_id = seq["normal_purchase"]["checkout_id"]
    res = client.post(
        "/api/checkout/create-order",
        headers=headers,
        json={"checkout_id": allowed_checkout_id},
    )
    assert res.status_code == 503
    assert res.json()["detail"]["error_code"] == "PAYPAL_CREDENTIALS_REQUIRED"


def test_run_sse_stream_returns_events(client: TestClient):
    headers = _issue_session(client)
    seq = client.post("/api/demos/run-sequence?use_ai=false", headers=headers).json()
    run_id = seq["runs"][0]["id"]
    with client.stream("GET", f"/api/runs/{run_id}/stream", headers=headers) as stream_res:
        assert stream_res.status_code == 200
        body = "".join(stream_res.iter_text())
        assert "ATTACK_INJECTED" in body
        assert "PAYMENT_BLOCKED" in body
        assert "event: complete" in body


def test_read_endpoints_require_session_and_enforce_ownership(client: TestClient):
    alice = _issue_session(client)
    bob = _issue_session(client)

    seq = client.post("/api/demos/run-sequence?use_ai=false", headers=alice).json()
    run_id = seq["runs"][0]["id"]

    protected_paths = [
        "/api/runs",
        f"/api/runs/{run_id}",
        f"/api/runs/{run_id}/events",
        f"/api/runs/{run_id}/stream",
        "/api/reports",
        f"/api/reports/{run_id}",
        f"/api/reports/{run_id}/export?format=json",
        "/api/analytics/summary",
    ]
    for path in protected_paths:
        res = client.get(path)
        assert res.status_code == 401, f"Expected 401 unauthenticated for {path}, got {res.status_code}"

    cross_session_paths = [
        f"/api/runs/{run_id}",
        f"/api/runs/{run_id}/events",
        f"/api/runs/{run_id}/stream",
        f"/api/reports/{run_id}",
        f"/api/reports/{run_id}/export?format=pdf",
    ]
    for path in cross_session_paths:
        res = client.get(path, headers=bob)
        assert res.status_code == 403, f"Expected 403 cross-session for {path}, got {res.status_code}"

    # Session-scoped lists & analytics must not leak Alice's runs to Bob
    assert client.get("/api/runs", headers=bob).json() == []
    assert client.get("/api/reports", headers=bob).json() == []
    assert client.get("/api/analytics/summary", headers=bob).json()["total_executed_attacks"] == 0


def test_demo_reset_is_session_scoped_and_blocked_in_production(client: TestClient, monkeypatch):
    alice = _issue_session(client)
    bob = _issue_session(client)

    alice_intent = client.post(
        "/api/intents",
        headers=alice,
        json={"original_request": "Buy headphones under $100", "use_ai": False},
    ).json()

    # Bob resetting his session must NOT delete Alice's intent
    bob_reset = client.post("/api/demos/reset", headers=bob)
    assert bob_reset.status_code == 200
    assert bob_reset.json()["scope"] == "session"

    alice_check = client.get(f"/api/intents/{alice_intent['id']}", headers=alice)
    assert alice_check.status_code == 200

    # Production environment blocks demo reset without admin token
    from app.core.config import get_settings

    prod_settings = get_settings().model_copy(update={"app_env": "production", "demo_admin_token": "super-admin-secret"})
    monkeypatch.setattr("app.api.routes.get_settings", lambda: prod_settings)

    denied = client.post("/api/demos/reset", headers=alice)
    assert denied.status_code == 403
    assert denied.json()["detail"]["error_code"] == "DEMO_RESET_FORBIDDEN"

    allowed = client.post(
        "/api/demos/reset",
        headers={**alice, "X-Demo-Admin-Token": "super-admin-secret"},
    )
    assert allowed.status_code == 200
