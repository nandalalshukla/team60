"""Student-facing questions and actions built from the support directory."""

from app.api.schemas import Contact, HandoffDraft, KnowledgeSource
from app.core.config import Settings
from app.pipeline.email_delivery import email_recipient

GENERAL_QUESTIONS = {
    "goal": "What would you most like help with right now?",
    "context": "What is happening that you would like help with? A short description is enough.",
    "previous_steps": "Have you already contacted a campus service about this?",
    "timing": "Is there a deadline we need to work around?",
}

DOMAIN_QUESTIONS = {
    "finance": "Which would help most right now: resolving a payment, checking a deadline or finding financial aid?",
    "accommodation": "Are you trying to fix a problem where you live, change rooms or find somewhere to stay?",
    "academics": "Is this about attendance, an exam or result, or a concern about how something was handled?",
    "health": "Are you looking for the campus clinic, a specific service or help with medical leave?",
    "mental_wellbeing": "What would feel most helpful right now? You can share as little as you like.",
}


def clarifying_question(focus: str, domain: str | None) -> str:
    if focus in ("goal", "context") and domain in DOMAIN_QUESTIONS:
        return DOMAIN_QUESTIONS[domain]
    return GENERAL_QUESTIONS[focus]


def guidance_steps(contacts: list[dict], notes: list[str], escalated: bool) -> list[str]:
    steps = []
    if contacts:
        contact = contacts[0]
        action = "Follow up with" if escalated else "Contact"
        steps.append(f"{action} {contact['name']} ({contact['role']}, {contact['department']}).")
        if contact.get("what_to_bring"):
            steps.append(f"Have this ready for the office: {contact['what_to_bring'].rstrip('.')}.")
    steps.extend(note.rstrip(".") + "." for note in dict.fromkeys(notes) if note)
    return steps[:4]


def knowledge_sources(documents) -> list[KnowledgeSource]:
    excerpts = dict.fromkeys((doc.metadata["source_title"], doc.page_content.strip()) for doc in documents)
    return [KnowledgeSource(title=title, excerpt=excerpt) for title, excerpt in excerpts]


def handoff_drafts(contacts: list[Contact], subtopic: str | None, settings: Settings) -> list[HandoffDraft]:
    drafts = []
    for contact in contacts:
        if contact.is_emergency:
            continue
        subject = f"Student support request — {subtopic}" if subtopic else "Student support request"
        drafts.append(HandoffDraft(
            contact_id=contact.id,
            subject=subject,
            body=(
                f"Hello {contact.name},\n\n"
                "I’m a student seeking support from your office.\n\n"
                "[Briefly explain what happened and what help you are requesting.]\n\n"
                "Could you let me know the next step and whether I should bring anything?\n\n"
                "Thank you,\n[Your name]"
            ),
            email_to=email_recipient(settings, contact.id),
        ))
    return drafts
