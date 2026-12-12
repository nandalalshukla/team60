"""Slot filling (SRS 5.4): which follow-up question to ask next.

Questions live in the slot_definitions table, so the data person can add or
change questions without touching code (NFR-09).
"""

from dataclasses import dataclass, field

from app.pipeline.text import normalize


@dataclass
class QuickReply:
    label: str  # what the chip shows
    value: str  # what we store in filled_slots / compare in routing rules


@dataclass
class SlotDef:
    domain: str
    sub_category: str
    slot_name: str
    question_text: str
    quick_replies: list[QuickReply] = field(default_factory=list)
    required: bool = True
    ask_order: int = 1

    @classmethod
    def from_row(cls, row: dict) -> "SlotDef":
        return cls(
            domain=row["domain"],
            sub_category=row["sub_category"],
            slot_name=row["slot_name"],
            question_text=row["question_text"],
            quick_replies=parse_quick_replies(row.get("quick_replies") or []),
            required=row.get("required", True),
            ask_order=row.get("ask_order", 1),
        )


def parse_quick_replies(raw: list) -> list[QuickReply]:
    """Accept ["Block A", ...] or [{"label": "Block A", "value": "A"}, ...]."""
    out = []
    for item in raw:
        if isinstance(item, dict):
            out.append(QuickReply(label=str(item["label"]), value=str(item.get("value", item["label"]))))
        else:
            out.append(QuickReply(label=str(item), value=str(item)))
    return out


def next_missing(
    defs: list[SlotDef], filled: dict[str, str], skipped: list[str], include_optional: bool = False
) -> SlotDef | None:
    """First slot (by ask_order) that is neither filled nor skipped.

    Optional slots are only asked in "uncapped" flows (e.g. scholarships),
    where the student opted in to a few extra questions.
    """
    for d in sorted(defs, key=lambda d: d.ask_order):
        if (d.required or include_optional) and d.slot_name not in filled and d.slot_name not in skipped:
            return d
    return None


def match_quick_reply(defn: SlotDef, text: str) -> str | None:
    """If the student tapped (or typed) one of the chips, return its value."""
    t = normalize(text)
    for qr in defn.quick_replies:
        if t in (normalize(qr.label), normalize(qr.value)):
            return qr.value
    return None


def normalize_value(defn: SlotDef | None, raw: str) -> str:
    """Map an LLM-extracted value onto a chip value when possible ('Block C' -> 'C')."""
    if defn is not None:
        hit = match_quick_reply(defn, raw)
        if hit is not None:
            return hit
    return raw.strip()


_EMPTY = {"", "none", "null", "unknown", "n/a", "na", "not specified", "not mentioned"}


def clean_slots(defs: list[SlotDef], raw: dict) -> dict[str, str]:
    """Keep only slots this sub-category knows about, with tidy values.

    LLMs sometimes invent slot names, say "unknown", or use a value that is not
    one of the chips. We drop those, so the bot asks the question instead of
    trusting a made-up answer (a wrong value would silently break rule matching).
    """
    by_name = {d.slot_name: d for d in defs}
    out = {}
    for name, value in (raw or {}).items():
        defn = by_name.get(name)
        if defn is None or value is None:
            continue
        value = str(value).strip()
        if value.lower() in _EMPTY:
            continue
        if defn.quick_replies:
            hit = match_quick_reply(defn, value)
            if hit is None:
                continue  # not an allowed value -> ask instead
            out[name] = hit
        else:
            out[name] = value
    return out
