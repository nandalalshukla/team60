"""Keyword guardrails (SRS 5.2, 6.2, 6.7) that run before any LLM call.

Layer 1 of the crisis check is this instant keyword scan: no network, so it
always works, even when the LLM or database is down. Layer 2 (the LLM safety
check) is in core/llm.py. The phrase lists live in content/safety.toml.
"""

from app.api.schemas import CrisisCard, Helpline
from app.core.content import Content
from app.pipeline.text import normalize


def keyword_crisis(content: Content, text: str) -> bool:
    return bool(content.crisis_re.search(normalize(text)))


def keyword_medical_emergency(content: Content, text: str) -> bool:
    return bool(content.medical_re.search(normalize(text)))


def prompt_injection(content: Content, text: str) -> bool:
    return bool(content.injection_re.search(normalize(text)))


def crisis_card(content: Content, helplines: list[Helpline] | None) -> CrisisCard:
    """Fixed text written by us (FR-13). Falls back to safety.toml numbers if the DB fails."""
    fallback = [Helpline(**h.model_dump()) for h in content.safety.fallback_helplines]
    return CrisisCard(message=content.bot.crisis.card, helplines=helplines or fallback)
