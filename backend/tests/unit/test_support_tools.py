from io import BytesIO
from uuid import uuid4

import pytest
from docx import Document
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import support_actions
from app.core.config import Settings
from app.core.ratelimit import RateLimiter
from app.pipeline import resource_search
from app.pipeline.letters import make_docx, make_pdf
from app.pipeline.orchestrator import Pipeline
from app.pipeline.router import RouterOutput
from app.pipeline.state import ConversationState
from app.pipeline.text import numbers_are_grounded

GATEWAY = {"X-Support-Email-Gateway": "test-" * 8}
CONTACT = "c_fin_fee_desk"


def test_each_domain_has_specific_agent_instructions(content):
    assert set(content.agent_profiles) == set(content.taxonomy.domains)
    assert "campus clinic" in content.agent_profiles["health"]
    assert "revaluation" in content.agent_profiles["academics"]


def test_generated_numbers_must_be_in_the_campus_evidence():
    assert numbers_are_grounded("The limit is Rs 6,00,000.", "Income limit is Rs 600000.")
    assert not numbers_are_grounded("It takes 14 days.", "Processing takes 7 days.")


@pytest.mark.asyncio
async def test_clarification_uses_one_relevant_question(content):
    agent = Pipeline(None, None, Settings(_env_file=None), content)
    state = ConversationState()
    route = RouterOutput(intent="need_support", domain="finance", confidence=0.3, clarification_focus="goal")
    reply = await agent._dispatch(state, [], "I need help with money", route, "finance")
    assert reply.reply_type == "clarify"
    assert "payment" in reply.text
    assert "deadline" in reply.text
    assert not reply.handoffs
    next_reply = await agent._dispatch(state, [], "I'm not sure", route, "finance")
    assert next_reply.reply_type == "followup"


def test_downloads_contain_the_reviewed_letter():
    body = "I’d like help with a fee payment.\n\nThe amount showed as pending."
    docx = Document(BytesIO(make_docx("Fee Desk", "Fee payment", body)))
    assert [p.text for p in docx.paragraphs] == ["To: Fee Desk", "Subject: Fee payment", "", *body.splitlines()]
    pdf = make_pdf("Fee Desk", "Student support — Fee payment", body, "")
    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")


def test_search_sends_only_directory_titles_and_accepts_exact_links(monkeypatch):
    class FakeSearch:
        status = 200

        def __init__(self, host, *, timeout):
            assert host == "api.search.brave.com"

        def request(self, method, path, headers):
            assert "Known+office" in path
            assert headers["X-Subscription-Token"] == "key"

        def getresponse(self):
            return self

        def read(self, limit):
            return b'{"web":{"results":[{"url":"https://maps.google.com/?q=Known+office"},{"url":"https://maps.google.com/?q=Unapproved"}]}}'

        def close(self):
            pass

    monkeypatch.setattr(resource_search, "HTTPSConnection", FakeSearch)
    approved = "https://maps.google.com/?q=Known+office"
    rows = [
        {"name": "Known office", "maps_url": approved},
        {"name": "Unapproved", "maps_url": "https://maps.google.com@wrong.test/?q=Unapproved"},
    ]
    result = resource_search.run_resource_search(rows, "key")
    assert result.web_status == "searched"
    assert [r.url for r in result.resources if r.found_online] == [approved]
    assert len(result.resources) == 1


def test_email_requires_gateway_explicit_approval_and_approved_recipient(monkeypatch):
    accepted = []
    attempts = {}
    session_id = uuid4()

    class FakeRepo:
        async def handoff_contact(self, session, contact):
            return {"name": "Fee Desk"} if (session, contact) == (session_id, CONTACT) else None

        async def reserve_email(self, session, contact, operation, limit):
            return attempts.get(operation, "reserved")

        async def finish_email(self, operation, status):
            attempts[operation] = status

        async def email_status(self, session, operation):
            return attempts.get(operation) if session == session_id else None

    app = FastAPI()
    app.include_router(support_actions.router)
    settings = Settings(
        _env_file=None,
        support_smtp_host="smtp.example.test",
        support_smtp_user="sender",
        support_smtp_password="test-password",
        support_email_from="support@example.test",
        support_email_gateway_token=GATEWAY["X-Support-Email-Gateway"],
        support_email_recipients={CONTACT: "staff@example.test"},
    )
    app.state.settings = settings
    app.state.repo = FakeRepo()
    app.state.limiter = RateLimiter(10)
    monkeypatch.setattr(support_actions, "deliver_email", lambda _settings, *message: accepted.append(message))
    operation = uuid4()
    request = {
        "operation_id": str(operation), "contact_id": CONTACT, "recipient": "staff@example.test",
        "subject": "Fee help", "body": "Could you direct me to the fee office?", "confirmed": True,
    }

    with TestClient(app) as client:
        path = f"/api/session/{session_id}/email"
        assert client.post(path, json=request).status_code == 403
        assert client.post(path, json={**request, "confirmed": False}, headers=GATEWAY).status_code == 422
        assert client.post(path, json={**request, "recipient": "other@example.test"}, headers=GATEWAY).status_code == 409
        assert not accepted
        assert client.post(path, json=request, headers=GATEWAY).json() == {"status": "sent"}
        assert client.post(path, json=request, headers=GATEWAY).json() == {"status": "sent"}
        assert client.get(f"{path}/{operation}", headers=GATEWAY).json() == {"status": "sent"}
    assert len(accepted) == 1
