"""Routing rules engine (SRS 4.3, FR-41): slots -> contact IDs.

The LLM never picks a contact. This deterministic function does, using rows
from routing_rules. Two styles of rules both work:

  combined:   {"complaint_type": "water", "block": "C"} -> [plumber, warden C]
  composable: {"complaint_type": "water"} -> [plumber]  +  {"block": "C"} -> [warden C]

All matching rules that have conditions are combined, in priority order.
A rule with an empty condition {} is the default and is only used when nothing
more specific matches. Escalation levels can start at 0 or 1: we count steps
from the lowest level that exists.
"""

from dataclasses import dataclass


@dataclass
class Rule:
    id: str
    condition: dict
    contact_ids: list[str]
    priority: int = 100
    escalation_level: int = 1
    note: str | None = None

    @classmethod
    def from_row(cls, row: dict) -> "Rule":
        return cls(
            id=str(row["id"]),
            condition=row.get("condition") or {},
            contact_ids=[str(c) for c in row["contact_ids"]],
            priority=row.get("priority", 100),
            escalation_level=row.get("escalation_level", 1),
            note=row.get("note"),
        )


def condition_matches(condition: dict, slots: dict[str, str]) -> bool:
    for k, expected in condition.items():
        actual = slots.get(k)
        if actual is None:
            return False
        options = expected if isinstance(expected, list) else [expected]
        if actual.strip().lower() not in {str(o).strip().lower() for o in options}:
            return False
    return True


def levels(rules: list[Rule]) -> list[int]:
    return sorted({r.escalation_level for r in rules})


def level_for_step(rules: list[Rule], step: int) -> int:
    """step 0 = first contact, 1 = next level up, ... capped at the top level."""
    lv = levels(rules)
    if not lv:
        return 0
    return lv[min(step, len(lv) - 1)]


def max_step(rules: list[Rule]) -> int:
    return max(len(levels(rules)) - 1, 0)


def select(rules: list[Rule], slots: dict[str, str], step: int = 0, max_contacts: int = 2) -> tuple[list[str], list[str]]:
    """-> (contact ids in display order, notes of the rules used)."""
    level = level_for_step(rules, step)
    matching = [r for r in rules if r.escalation_level == level and condition_matches(r.condition, slots)]
    specific = [r for r in matching if r.condition]
    chosen = specific or [r for r in matching if not r.condition]
    # Lower priority number first; on ties, the more specific rule first.
    chosen.sort(key=lambda r: (r.priority, -len(r.condition)))

    ids: list[str] = []
    notes: list[str] = []
    for rule in chosen:
        added = False
        for cid in rule.contact_ids:
            if cid not in ids and len(ids) < max_contacts:
                ids.append(cid)
                added = True
        if added and rule.note:
            notes.append(rule.note)
    return ids, notes
