"""Router / safety output models and the context text fed into the router prompt.

LangChain note: `llm.with_structured_output(Model)` sends the Pydantic model to
the LLM as a JSON schema and parses the answer back into a Model instance.
Field descriptions are part of what the model reads, so they act as extra
instructions. We build a stricter copy of RouterOutput at runtime whose
domain / sub_category / info_topic are enums taken from content/taxonomy.toml,
so the LLM physically cannot answer with a key that doesn't exist.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model, field_validator

from app.core.content import Taxonomy
from app.pipeline.slots import SlotDef
from app.pipeline.state import ConversationState


class SlotValue(BaseModel):
    name: str
    value: str


class RouterOutput(BaseModel):
    """Classification of the student's latest message."""

    model_config = ConfigDict(extra="ignore")

    intent: Literal["simple_info", "need_support", "wellbeing_chat", "coursework_deadline", "about", "greeting", "out_of_scope"]
    domain: str | None = Field(None, description="Domain key, or null if none fits")
    sub_category: str | None = Field(None, description="Sub-category key of that domain, or null")
    # Lists of {name, value} rather than dicts: Gemini's structured output does not
    # reliably fill free-form objects; lists of small objects work everywhere.
    filled_slots: list[SlotValue] = Field(default_factory=list, description="Slots the student clearly stated")
    confidence: float = Field(0.5, description="0 to 1: how sure you are about domain and sub_category")
    escalate: bool = Field(False, description="True only if the student says the contact we gave did not help")
    secondary_domain: str | None = Field(None, description="A second domain also worth offering, or null")
    info_topic: str | None = Field(None, description="Only when intent is simple_info")
    deadline_status: Literal["upcoming", "passed"] | None = Field(None, description="Coursework deadline timing only when the student makes it clear")
    info_params: list[SlotValue] = Field(
        default_factory=list, description="name is one of department, year, semester, division, day, office"
    )

    # ---- leniency: small LLM quirks must not become validation errors
    @field_validator("filled_slots", "info_params", mode="before")
    @classmethod
    def _pairs(cls, v):
        if v is None:
            return []
        if isinstance(v, dict):  # also lets code/tests pass {"block": "C"}
            return [{"name": k, "value": str(val)} for k, val in v.items() if val is not None]
        out = []
        for p in v:
            if isinstance(p, SlotValue):
                out.append(p)
            elif isinstance(p, dict) and p.get("name") and p.get("value") is not None:
                out.append({"name": str(p["name"]), "value": str(p["value"])})
        return out

    @field_validator("confidence", mode="before")
    @classmethod
    def _clamp(cls, v):
        try:
            return min(max(float(v), 0.0), 1.0)
        except (TypeError, ValueError):
            return 0.5

    @field_validator("escalate", mode="before")
    @classmethod
    def _bool(cls, v):
        return bool(v) if v is not None else False

    def slots(self) -> dict[str, str]:
        return {s.name: str(s.value) for s in self.filled_slots}

    def params(self) -> dict[str, str]:
        return {s.name: str(s.value) for s in self.info_params}


class SafetyCheck(BaseModel):
    """Risk level of the student's latest message."""

    model_config = ConfigDict(extra="ignore")

    level: Literal["none", "concern", "crisis"]
    reason: str = Field("", description="A few words, for logs only")


def strict_router_model(tax: Taxonomy) -> type[RouterOutput]:
    """RouterOutput whose keys are enums from the taxonomy (sent to the LLM)."""
    domains = tuple(tax.chip_domains)
    subs = tuple(sorted({s for d in tax.chip_domains.values() for s in d.sub_categories}))
    topics = tuple(tax.info_topics)
    return create_model(
        "RouterOutput",
        __base__=RouterOutput,
        domain=(Literal[domains] | None, Field(None, description="Domain key, or null if none fits")),
        sub_category=(Literal[subs] | None, Field(None, description="Sub-category key of that domain, or null")),
        secondary_domain=(Literal[domains] | None, Field(None, description="A second domain also worth offering")),
        info_topic=(Literal[topics] | None, Field(None, description="Only when intent is simple_info")),
    )


# ------------------------------------------------------------------ prompt context


def render_catalog(tax: Taxonomy, catalog: list[SlotDef]) -> str:
    lines = []
    for domain, d in tax.chip_domains.items():
        lines.append(f"{domain} ({d.label}):")
        for sub, sc in d.sub_categories.items():
            defs = sorted((s for s in catalog if s.domain == domain and s.sub_category == sub), key=lambda s: s.ask_order)
            slots = ", ".join(
                s.slot_name + (f" [{' | '.join(q.value for q in s.quick_replies)}]" if s.quick_replies else " [free text]")
                for s in defs
            )
            lines.append(f"  - {sub}: {sc.hint}. Slots: {slots or 'none'}")
    return "\n".join(lines)


def render_departments(departments: list[dict]) -> str:
    return ", ".join(f"{d['code']} = {d['name']}" for d in departments) or "none listed"


def render_info_topics(tax: Taxonomy) -> str:
    return "\n".join(f"- {k}: {t.hint}" for k, t in tax.info_topics.items())


def render_state(state: ConversationState) -> str:
    parts = []
    if state.domain:
        parts.append(f"Current topic: {state.domain} / {state.sub_category or 'not chosen yet'}.")
        if state.filled_slots:
            parts.append("Known slots: " + ", ".join(f"{k}={v}" for k, v in state.filled_slots.items()) + ".")
        if state.pending_slot:
            parts.append(f"The bot just asked the student about the slot '{state.pending_slot}'.")
    else:
        parts.append("No topic yet.")
    if state.last_answer:
        la = state.last_answer
        parts.append(f"Earlier the bot already gave contacts for {la.domain} / {la.sub_category}.")
    if state.coursework_deadline == "waiting":
        parts.append("The bot asked whether the assignment deadline is still ahead or has already passed.")
    if state.pending_info:
        parts.append(f"The bot asked for the {state.pending_info.asking} to answer a {state.pending_info.topic} question.")
    return " ".join(parts)


def router_inputs(tax: Taxonomy, catalog: list[SlotDef], departments: list[dict], state: ConversationState) -> dict:
    return {
        "catalog": render_catalog(tax, catalog),
        "departments": render_departments(departments),
        "info_topics": render_info_topics(tax),
        "state": render_state(state),
    }
