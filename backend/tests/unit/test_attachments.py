from base64 import b64encode
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import router
from app.core.config import BACKEND_DIR, Settings
from app.core.content import load_content
from app.pipeline.orchestrator import Pipeline
from app.pipeline.state import ConversationState


def test_chat_uses_attachment_context_without_storing_file_data():
    settings = Settings(_env_file=None)
    content = load_content(str(BACKEND_DIR / "content"))
    repo = SimpleNamespace(
        load_state=AsyncMock(return_value=ConversationState()),
        recent_messages=AsyncMock(return_value=[]),
        slot_catalog=AsyncMock(return_value=[]),
        departments=AsyncMock(return_value=[]),
        add_message=AsyncMock(),
        save_state=AsyncMock(),
    )
    llm = SimpleNamespace(
        attachment_context=AsyncMock(return_value="A notice about a fee waiver."),
        safety=AsyncMock(return_value="none"),
        route=AsyncMock(return_value=None),
    )
    app = FastAPI()
    app.include_router(router)
    app.state.content = content
    app.state.limiter = SimpleNamespace(allow=lambda _: True)
    app.state.demo = SimpleNamespace(enabled=False, mode="off")
    app.state.pipeline = Pipeline(repo, llm, settings, content)
    client = TestClient(app)
    session_id = uuid4()
    payload = {"session_id": str(session_id), "message": ""}
    text = b64encode(b"Synthetic fee waiver notice").decode()

    assert client.post("/api/chat", json=payload).status_code == 422
    invalid = client.post("/api/chat", json={
        **payload, "attachments": [{"mime_type": "image/png", "data": text}],
    })
    assert invalid.status_code == 422
    llm.attachment_context.assert_not_awaited()

    response = client.post("/api/chat", json={
        **payload, "attachments": [{"mime_type": "text/plain", "data": text}],
    })
    assert response.status_code == 200
    assert response.json()["reply_type"] == "clarify"
    llm.attachment_context.assert_awaited_once_with("", [{"type": "text", "text": "Synthetic fee waiver notice"}])
    assert "A notice about a fee waiver." in llm.safety.await_args.args[0]
    assert "A notice about a fee waiver." in llm.route.await_args.args[0]
    assert repo.add_message.await_args_list[0].args == (session_id, "user", "Shared an attachment.", None)
