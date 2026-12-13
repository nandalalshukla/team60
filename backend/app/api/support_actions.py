"""Explicit student actions. Models have no direct access to these routes."""

import asyncio
from hmac import compare_digest
from logging import getLogger
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.api.schemas import ApprovedEmail, EmailReceipt, ResourceSearch, ReviewedLetter
from app.pipeline.email_delivery import deliver_email, email_recipient
from app.pipeline.letters import UnsupportedLetterText, make_docx, make_pdf

router = APIRouter(prefix="/api/session")
log = getLogger(__name__)


async def validated_contact(request: Request, session_id: UUID, contact_id: str) -> dict:
    st = request.app.state
    if not st.limiter.allow(f"handoff:{session_id}"):
        raise HTTPException(429, "Too many requests. Please try again in a minute.")
    contact = await st.repo.handoff_contact(session_id, contact_id)
    if not contact:
        raise HTTPException(404, "Open a new support reply for this contact to use this action.")
    return contact


def require_email_gateway(request: Request) -> None:
    expected = request.app.state.settings.support_email_gateway_token.get_secret_value()
    provided = request.headers.get("X-Support-Email-Gateway", "")
    if len(expected) < 32 or not compare_digest(expected.encode(), provided.encode()):
        raise HTTPException(403, "Direct email requires an authenticated campus connection.")


@router.post("/{session_id}/letter/{kind}")
async def export_letter(session_id: UUID, kind: Literal["pdf", "docx"], body: ReviewedLetter, request: Request) -> Response:
    contact = await validated_contact(request, session_id, body.contact_id)
    fields = (contact["name"], body.subject, body.body)
    try:
        if kind == "pdf":
            content = await asyncio.to_thread(make_pdf, *fields, request.app.state.settings.support_pdf_font)
            media_type = "application/pdf"
        else:
            content = await asyncio.to_thread(make_docx, *fields)
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    except UnsupportedLetterText as error:
        raise HTTPException(422, str(error)) from error
    return Response(content, media_type=media_type, headers={
        "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="support-letter.{kind}"',
    })


@router.post("/{session_id}/email", response_model=EmailReceipt)
async def send_email(session_id: UUID, body: ApprovedEmail, request: Request):
    require_email_gateway(request)
    st = request.app.state
    recipient = email_recipient(st.settings, body.contact_id)
    if not recipient or recipient != body.recipient:
        raise HTTPException(409, "This email recipient is unavailable or has changed. Open a fresh support reply.")
    await validated_contact(request, session_id, body.contact_id)

    if "[Briefly explain" in body.body or "[Your name]" in body.body:
        raise HTTPException(422, "Replace or remove the placeholders before sending.")
    reservation = await st.repo.reserve_email(
        session_id, body.contact_id, body.operation_id, st.settings.support_email_hourly_limit
    )
    if reservation == "limited":
        raise HTTPException(429, "The email limit was reached. Try again later or download the letter.")
    if reservation in ("conflict", "unavailable"):
        raise HTTPException(409, "This action is no longer available.")
    if reservation != "reserved":
        return JSONResponse({"status": reservation}, headers={"Cache-Control": "no-store"})

    status = "sent"
    try:
        await asyncio.to_thread(deliver_email, st.settings, recipient, body.subject, body.body, body.operation_id)
    except Exception as error:
        # SMTP can fail after accepting the message. Never retry an uncertain send automatically.
        log.warning("SMTP delivery could not be confirmed (%s)", type(error).__name__)
        status = "unconfirmed"
    await st.repo.finish_email(body.operation_id, status)
    return JSONResponse({"status": status}, headers={"Cache-Control": "no-store"})


@router.get("/{session_id}/email/{operation_id}", response_model=EmailReceipt)
async def email_status(session_id: UUID, operation_id: UUID, request: Request, response: Response):
    require_email_gateway(request)
    st = request.app.state
    if not st.limiter.allow(f"handoff:{session_id}"):
        raise HTTPException(429, "Too many requests. Please try again in a minute.")
    status = await st.repo.email_status(session_id, operation_id)
    if not status:
        raise HTTPException(404, "No email status was found for this action.")
    response.headers["Cache-Control"] = "no-store"
    return {"status": status}


@router.get("/{session_id}/resources/{domain}", response_model=ResourceSearch)
async def resources(session_id: UUID, domain: Literal["health", "accommodation"], request: Request, response: Response):
    st = request.app.state
    if not st.limiter.allow(f"resources:{session_id}"):
        raise HTTPException(429, "Too many searches. Please try again in a minute.")
    if not await st.repo.has_session(session_id):
        raise HTTPException(404, "Start a support chat before searching for resources.")
    response.headers["Cache-Control"] = "no-store"
    return await st.pipeline.directory.search(domain)
