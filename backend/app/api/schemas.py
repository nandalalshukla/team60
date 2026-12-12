"""Request/response models: the contract with the frontend.

Shapes follow the data guide, section 3.5 ("Backend models"). The frontend's
TypeScript types should copy ChatRequest and ChatResponse exactly.
"""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ReplyType = Literal["followup", "answer", "info", "crisis", "clarify", "fallback"]
# Domain keys come from content/taxonomy.toml (health, mental_wellbeing, finance, academics,
# accommodation, general), so they are plain strings here and validated by the pipeline.
DomainKey = str


class ChatRequest(BaseModel):
    session_id: UUID  # from POST /api/session
    message: str = Field(min_length=1, max_length=1000)
    selected_domain: DomainKey | None = None  # set when a domain button was tapped


class QuickReply(BaseModel):
    label: str  # what the chip shows
    value: str  # stable value; sending either label or value back works


class Contact(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    role: str
    department: str
    domain: str
    phone: str
    email: str | None = None
    office_location: str | None = None
    hours: str | None = None
    what_to_bring: str | None = None
    is_emergency: bool = False


class Scheme(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    type: str
    benefit: str
    max_family_income: int | None = None
    min_percentage: float | None = None
    allowed_categories: list[str] | None = None
    allowed_years: list[int] | None = None
    deadline: date | None = None
    documents_needed: str | None = None
    apply_contact_id: str | None = None


class SchemeResult(BaseModel):
    scheme: Scheme
    status: Literal["eligible", "maybe_eligible"]
    reason: str


class Place(BaseModel):
    """Hostels / PGs and health providers."""

    id: str
    name: str
    kind: Literal["hostel", "health"]
    detail: str  # rent range or specialty, already formatted
    distance_km: float
    phone: str
    maps_url: str | None = None
    note: str | None = None


class Helpline(BaseModel):
    name: str
    number: str
    available: str
    scope: str


class CrisisCard(BaseModel):
    message: str
    helplines: list[Helpline]


class ChatResponse(BaseModel):
    reply_type: ReplyType
    text: str
    domain: DomainKey | None = None
    quick_replies: list[QuickReply] = []
    contacts: list[Contact] = []
    schemes: list[SchemeResult] = []
    places: list[Place] = []
    crisis: CrisisCard | None = None


class SessionResponse(BaseModel):
    session_id: UUID


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: str
    llm: str
    demo_mode: str
    content_warnings: list[str] = []  # mismatches between content/*.toml and the database
