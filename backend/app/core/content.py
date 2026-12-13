"""Loads the editable content in backend/content/ (TOML + prompt files).

Everything the team may want to tweak without touching Python lives there:
bot texts, the domain taxonomy, special flows, safety keywords and the LLM prompts.
Each file is validated by a Pydantic model, so a typo fails at startup, not mid-demo.
"""

import re
import tomllib
from functools import lru_cache
from pathlib import Path

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from pydantic import BaseModel, Field

# ------------------------------------------------------------------ bot.toml


class Brand(BaseModel):
    bot_name: str
    university: str


class Chip(BaseModel):
    label: str
    value: str


class Messages(BaseModel):
    welcome: str
    clarify: str
    out_of_scope: str
    not_sure: str
    error: str
    attachment_error: str = "I couldn’t read the attachments. Try another file or describe what it contains."
    rate_limited: str
    thanks: str
    glad: str
    something_else: str
    safe: str
    escalation_top: str
    offer_second: str
    switch_topic: str
    fallback_answer: str
    fallback_bring: str
    fallback_schemes: str
    fallback_places: str


class CrisisTexts(BaseModel):
    first: str
    urgent: str
    reask: str
    card: str
    concern: str


class Chips(BaseModel):
    that_helped: Chip
    something_else: Chip
    start_over: Chip
    skip: Chip
    safe: Chip
    not_safe: Chip
    offer_second: Chip
    switch_topic: Chip


class SafetyAnswers(BaseModel):
    safe: list[str]
    not_safe: list[str]
    thanks_words: list[str]


class BotContent(BaseModel):
    brand: Brand
    messages: Messages
    crisis: CrisisTexts
    chips: Chips
    safety_answers: SafetyAnswers
    info_questions: dict[str, str]


# ------------------------------------------------------------------ taxonomy.toml


class SubCategory(BaseModel):
    label: str
    hint: str


class DomainDef(BaseModel):
    label: str
    chip: bool = True  # shown as a button and offered to the router
    ask: str
    ack: str
    offer: str
    tone: str = ""
    sub_categories: dict[str, SubCategory]


class InfoTopic(BaseModel):
    hint: str
    key_date_type: str | None = None


class Handoff(BaseModel):
    from_: str = Field(alias="from")
    slot: str
    value: str
    to: str


class HostelFlow(BaseModel):
    sub_category: str
    gender_slot: str
    budget_slot: str


class SpecialistFlow(BaseModel):
    sub_category: str
    slot: str
    map: dict[str, str] = {}


class SchemeFlow(BaseModel):
    sub_category: str


class WellbeingContacts(BaseModel):
    concern: list[str] = []
    after_safe: list[str] = []


class Flows(BaseModel):
    helpdesk: str
    medical_emergency: str
    max_followups: int = 3
    max_contacts: int = 2
    kb_results: int = 4
    uncapped: list[str] = []
    always_include: dict[str, list[str]] = {}
    wellbeing_contacts: WellbeingContacts = WellbeingContacts()
    helplines: dict[str, str] = {}
    intros: dict[str, str] = {}
    handoffs: list[Handoff] = []
    schemes: SchemeFlow
    hostels: HostelFlow
    specialists: SpecialistFlow


class Taxonomy(BaseModel):
    domains: dict[str, DomainDef]
    info_topics: dict[str, InfoTopic]
    flows: Flows
    ranges: dict[str, dict[str, str]] = {}
    department_aliases: dict[str, list[str]] = {}

    @property
    def chip_domains(self) -> dict[str, DomainDef]:
        return {k: d for k, d in self.domains.items() if d.chip}

    def has(self, domain: str | None, sub: str | None) -> bool:
        return bool(domain in self.domains and sub in self.domains[domain].sub_categories)


def key(domain: str | None, sub: str | None) -> str:
    """'finance', 'scholarship' -> 'finance.scholarship' (the form used in taxonomy.toml)."""
    return f"{domain}.{sub}"


def split_key(value: str) -> tuple[str, str]:
    domain, _, sub = value.partition(".")
    return domain, sub


# ------------------------------------------------------------------ safety.toml


class FallbackHelpline(BaseModel):
    name: str
    number: str
    available: str
    scope: str


class SafetyContent(BaseModel):
    crisis: list[str]
    medical_emergency: list[str]
    prompt_injection: list[str]
    fallback_helplines: list[FallbackHelpline]

    def compiled(self, name: str) -> re.Pattern:
        return re.compile(r"\b(" + "|".join(getattr(self, name)) + r")\b")


# ------------------------------------------------------------------ prompts/*.md

PROMPT_VARIABLES = {
    "router": {"catalog", "departments", "info_topics", "state"},
    "safety": set(),
    "reply": {"facts", "tone"},
}


def build_prompt(name: str, text: str, brand: Brand) -> ChatPromptTemplate:
    """System prompt from the file + recent history + the student's message.

    LangChain note: ChatPromptTemplate fills `{placeholders}` at invoke time;
    .partial() fills some now (the brand), and MessagesPlaceholder("history")
    splices in earlier chat turns.
    """
    prompt = ChatPromptTemplate.from_messages(
        [("system", text), MessagesPlaceholder("history"), ("human", "{message}")]
    )
    allowed = PROMPT_VARIABLES[name] | {"bot_name", "university", "history", "message"}
    unknown = set(prompt.input_variables) - allowed
    if unknown:
        raise ValueError(f"prompts/{name}.md uses unknown placeholder(s) {sorted(unknown)}; allowed: {sorted(allowed)}")
    used = {v for v in ("bot_name", "university") if v in prompt.input_variables}
    return prompt.partial(**{v: getattr(brand, v) for v in used})


# ------------------------------------------------------------------ everything


class Content:
    def __init__(self, directory: Path):
        self.dir = directory
        self.bot = BotContent.model_validate(_toml(directory / "bot.toml"))
        self.taxonomy = Taxonomy.model_validate(_toml(directory / "taxonomy.toml"))
        self.safety = SafetyContent.model_validate(_toml(directory / "safety.toml"))
        self._fill_brand()
        self.prompts = {
            name: build_prompt(name, (directory / "prompts" / f"{name}.md").read_text(encoding="utf-8"), self.bot.brand)
            for name in PROMPT_VARIABLES
        }
        self.crisis_re = self.safety.compiled("crisis")
        self.medical_re = self.safety.compiled("medical_emergency")
        self.injection_re = self.safety.compiled("prompt_injection")

    def _fill_brand(self) -> None:
        """Replace {bot_name} / {university} inside bot texts once, at load time."""
        brand = self.bot.brand
        for group in (self.bot.messages, self.bot.crisis):
            for field, value in list(group):
                setattr(group, field, value.replace("{bot_name}", brand.bot_name).replace("{university}", brand.university))


def _toml(path: Path) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


@lru_cache
def load_content(directory: str) -> Content:
    return Content(Path(directory))
