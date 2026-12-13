"""Conversation state, stored as JSON in sessions.state.

This is what lets the bot remember, between two HTTP requests, that it is in
the middle of a "hostel water complaint" and has already asked for the block.
"""

from typing import Literal

from pydantic import BaseModel, Field


class LastAnswer(BaseModel):
    """What we answered last, so 'the HOD didn't help' can escalate it."""

    domain: str
    sub_category: str
    filled_slots: dict[str, str] = {}


class PendingInfo(BaseModel):
    """A simple-info question waiting for one more detail (e.g. department)."""

    topic: str
    params: dict[str, str] = {}
    asking: str  # which param we asked for


class ConversationState(BaseModel):
    domain: str | None = None
    sub_category: str | None = None
    filled_slots: dict[str, str] = {}
    skipped_slots: list[str] = []
    pending_slot: str | None = None  # the slot our last follow-up asked about
    awaiting_sub_category: bool = False  # we asked "what is it about?"
    questions_asked: int = 0  # FR-32 cap
    handoff_from: str | None = None  # e.g. cannot_pay -> scholarship check (see taxonomy.toml handoffs)

    escalation_step: int = 0  # 0 = first contact; +1 each time the student says it did not help
    last_answer: LastAnswer | None = None

    secondary_domain: str | None = None  # FR-22: offered after the main answer
    pending_info: PendingInfo | None = None
    coursework_deadline: Literal["waiting", "upcoming", "passed"] | None = None

    crisis_active: bool = False  # FR-15: stay on the crisis path until "I'm safe"
    concern_shown: bool = False
    awaiting_safety: bool = False  # we just asked "Are you safe right now?"

    def reset_flow(self) -> None:
        """Forget the current topic but keep safety flags."""
        keep = {"crisis_active": self.crisis_active, "concern_shown": self.concern_shown}
        fresh = ConversationState(**keep)
        for field in ConversationState.model_fields:
            setattr(self, field, getattr(fresh, field))

    def start_topic(self, domain: str, sub_category: str | None, slots: dict[str, str] | None = None) -> None:
        secondary = self.secondary_domain
        self.reset_flow()
        self.domain = domain
        self.sub_category = sub_category
        self.filled_slots = dict(slots or {})
        self.secondary_domain = secondary


class Turn(BaseModel):
    """One past message, used as context for the LLM."""

    role: str = Field(pattern="^(user|assistant)$")
    content: str
