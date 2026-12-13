"""The four endpoints from SRS section 8."""

import logging
from hashlib import sha256
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.api.attachments import attachment_parts
from app.api.schemas import ChatRequest, ChatResponse, HealthResponse, QuickReply, SessionResponse
from app.core.checks import content_warnings
from app.pipeline import crisis

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


@router.post("/session", response_model=SessionResponse)
async def create_session(request: Request) -> SessionResponse:
    try:
        return SessionResponse(session_id=await request.app.state.repo.create_session())
    except Exception:
        # Offline demo: the chat endpoint creates the row later if the DB comes back.
        log.warning("could not create session in DB, issuing a local id", exc_info=True)
        return SessionResponse(session_id=uuid4())


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request):
    st = request.app.state
    content = st.content
    sid = str(body.session_id)

    if not st.limiter.allow(sid):  # NFR-10
        resp = ChatResponse(reply_type="fallback", text=content.bot.messages.rate_limited)
        return JSONResponse(status_code=429, content=resp.model_dump(mode="json"))

    try:
        attachments = attachment_parts(body.attachments)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    demo = st.demo
    key = None
    if demo.enabled:
        demo_message = body.message
        if body.attachments:
            fingerprint = sha256("\n".join(f"{item.mime_type}:{item.data}" for item in body.attachments).encode()).hexdigest()
            demo_message = f"{demo_message} attachment {fingerprint}"
        key = demo.next_key(sid, demo_message, body.selected_domain)
    if demo.mode == "replay" and (cached := demo.get(key)):
        return cached

    try:
        resp = await st.pipeline.handle(body.session_id, body.message, body.selected_domain, attachments=attachments)
    except Exception:
        # Database or network down. A crisis message must still get help.
        log.exception("chat failed")
        chips = content.bot.chips
        if crisis.keyword_crisis(content, body.message):
            return ChatResponse(
                reply_type="crisis",
                text=content.bot.crisis.first,
                domain="mental_wellbeing",
                quick_replies=[QuickReply(**chips.safe.model_dump()), QuickReply(**chips.not_safe.model_dump())],
                crisis=crisis.crisis_card(content, None),
            )
        return ChatResponse(
            reply_type="fallback",
            text=content.bot.messages.error,
            quick_replies=st.pipeline.domain_chips() + [QuickReply(**chips.start_over.model_dump())],
        )

    if demo.mode == "record":
        demo.put(key, resp)
    return resp


@router.delete("/session/{session_id}", status_code=204)
async def delete_session(session_id: UUID, request: Request) -> Response:
    """FR-05 Start over: forget everything about this session."""
    request.app.state.demo.reset(str(session_id))
    try:
        await request.app.state.repo.delete_session(session_id)
    except Exception:
        log.warning("delete session failed", exc_info=True)
    return Response(status_code=204)


@router.get("/health", response_model=HealthResponse)
async def health(request: Request, deep: bool = False) -> HealthResponse:
    """ok = database reachable and an LLM key is set. ?deep=true also calls each LLM once."""
    st = request.app.state
    warnings: list[str] = []
    try:
        db = "ok" if await st.repo.ping() else "error"
        warnings = await content_warnings(st.content, st.repo)
    except Exception as exc:
        db = f"error: {type(exc).__name__}"

    llm = "ok" if st.llm.configured else f"missing {st.llm.key_name}"
    if deep and st.llm.configured:
        try:
            await st.llm.ping()
        except Exception as exc:
            llm = f"error: {type(exc).__name__}: {str(exc)[:120]}"

    return HealthResponse(
        status="ok" if db == "ok" and llm == "ok" else "degraded",
        database=db,
        llm=llm,
        demo_mode=st.settings.demo_mode,
        content_warnings=warnings,
    )
