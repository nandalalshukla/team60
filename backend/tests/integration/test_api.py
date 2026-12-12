"""HTTP-level tests of the four endpoints (SRS section 8), real DB, fake LLM."""

from uuid import uuid4

import httpx
import pytest

from app.main import build_app

pytestmark = pytest.mark.db


@pytest.fixture
async def make_client(repo, fake_llm, test_settings, tmp_path):
    """Factory: build the real FastAPI app with a fake LLM and run its lifespan."""
    opened = []

    async def _make(**overrides):
        settings = test_settings.model_copy(update={"demo_cache_path": str(tmp_path / "demo.json"), **overrides})
        app = build_app(settings, llm=fake_llm, embeddings=False)
        ctx = app.router.lifespan_context(app)
        await ctx.__aenter__()
        opened.append(ctx)
        transport = httpx.ASGITransport(app=app)
        return httpx.AsyncClient(transport=transport, base_url="http://test")

    yield _make
    for ctx in opened:
        await ctx.__aexit__(None, None, None)


async def test_session_chat_delete_roundtrip(make_client, fake_llm):
    client = await make_client()
    sid = (await client.post("/api/session")).json()["session_id"]

    fake_llm.route_to("no water in block C", intent="need_support", domain="accommodation",
                      sub_category="hostel_complaint", filled_slots={"complaint_type": "water", "block": "C"})
    r = await client.post("/api/chat", json={"session_id": sid, "message": "no water in block C", "selected_domain": None})
    assert r.status_code == 200
    body = r.json()
    # Exact contract from SRS 8.1
    assert set(body) == {"reply_type", "text", "domain", "quick_replies", "contacts", "schemes", "places", "crisis"}
    assert body["reply_type"] == "answer" and body["domain"] == "accommodation"
    assert body["contacts"][0]["phone"] == "+91 20 4000 1501"
    assert {"name", "role", "department", "phone", "email", "office_location", "hours", "what_to_bring"} <= set(body["contacts"][0])
    assert {"label", "value"} == set(body["quick_replies"][0])

    assert (await client.delete(f"/api/session/{sid}")).status_code == 204


async def test_chat_validation(make_client):
    client = await make_client()
    assert (await client.post("/api/chat", json={"session_id": "not-a-uuid", "message": "hi"})).status_code == 422
    assert (await client.post("/api/chat", json={"session_id": str(uuid4()), "message": ""})).status_code == 422


async def test_unknown_session_is_created_on_first_message(make_client, fake_llm):
    client = await make_client()
    fake_llm.route_to("hi", intent="greeting")
    r = await client.post("/api/chat", json={"session_id": str(uuid4()), "message": "hi"})
    assert r.status_code == 200 and r.json()["reply_type"] == "clarify"


async def test_health(make_client):
    client = await make_client()
    body = (await client.get("/api/health")).json()
    assert {k: body[k] for k in ("status", "database", "llm", "demo_mode")} == {
        "status": "ok", "database": "ok", "llm": "ok", "demo_mode": "off"
    }
    # The fixture leaves some sub-categories without rules on purpose: reported, not fatal.
    assert any("finance.refund" in w for w in body["content_warnings"])


async def test_rate_limit(make_client, fake_llm):
    client = await make_client(rate_limit_per_minute=3)
    fake_llm.route_to("hi", intent="greeting")
    sid = str(uuid4())
    codes = [(await client.post("/api/chat", json={"session_id": sid, "message": "hi"})).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


async def test_cors_only_frontend_origin(make_client):
    client = await make_client(frontend_origins="http://localhost:3000")
    ok = await client.options("/api/chat", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    bad = await client.options("/api/chat", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in bad.headers


async def test_demo_record_then_replay_without_llm_or_db(make_client, fake_llm):
    fake_llm.route_to("no water in block C", intent="need_support", domain="accommodation",
                      sub_category="hostel_complaint", filled_slots={"complaint_type": "water", "block": "C"})
    rec = await make_client(demo_mode="record")
    sid = str(uuid4())
    recorded = (await rec.post("/api/chat", json={"session_id": sid, "message": "no water in block C"})).json()

    # Replay with a broken database URL and an LLM that would fail: still served.
    fake_llm.fail_route = True
    rep = await make_client(demo_mode="replay", database_url="postgresql://nobody@127.0.0.1:1/none")
    replayed = (await rep.post("/api/chat", json={"session_id": str(uuid4()), "message": "No water in block C!"})).json()
    assert replayed == recorded


async def test_crisis_card_even_when_database_is_down(make_client):
    client = await make_client(database_url="postgresql://nobody@127.0.0.1:1/none")
    r = await client.post("/api/chat", json={"session_id": str(uuid4()), "message": "I want to kill myself"})
    body = r.json()
    assert body["reply_type"] == "crisis"
    assert any(h["number"] == "112" for h in body["crisis"]["helplines"])
    assert body["quick_replies"][0] == {"label": "I'm safe", "value": "safe"}
