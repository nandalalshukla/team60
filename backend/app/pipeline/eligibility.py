"""Scheme eligibility (SRS 6.4). A rule check, never an AI guess.

Student answers come from slots: year, category, income_range, percentage.
Range slot values (e.g. income_range "2l_4l") are translated through
[ranges] in content/taxonomy.toml into "lo-hi" strings (hi exclusive),
or "lo+" for open-ended ones. A typed number like "78" or "78%" also works.
"""

import math
import re
from dataclasses import dataclass
from typing import Literal

from app.pipeline.text import inr

Status = Literal["eligible", "maybe_eligible", "not_eligible"]


def parse_range(value: str | None) -> tuple[float, float] | None:
    if not value:
        return None
    v = value.replace(",", "").replace(" ", "").replace("%", "").lower()
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)\+", v):
        return float(m[1]), math.inf
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", v):
        return float(m[1]), float(m[2])
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)", v):
        return float(m[1]), float(m[1])
    return None


def resolve_range(slot: str, value: str | None, ranges: dict[str, dict[str, str]]) -> tuple[float, float] | None:
    """'2l_4l' -> (200000, 400000) via taxonomy.toml; '78%' -> (78, 78)."""
    if value is None:
        return None
    mapped = ranges.get(slot, {}).get(value.strip().lower(), value)
    return parse_range(mapped)


def parse_year(value: str | None) -> int | None:
    m = re.search(r"\d", value or "")
    return int(m[0]) if m else None


@dataclass
class EligibilityResult:
    scheme: dict
    status: Status
    reason: str


def check_scheme(scheme: dict, answers: dict[str, str], ranges: dict[str, dict[str, str]] | None = None) -> EligibilityResult:
    ranges = ranges or {}
    passed: list[str] = []
    unknown: list[str] = []
    failed: list[str] = []

    years = scheme.get("allowed_years")
    if years:
        year = parse_year(answers.get("year"))
        if year is None:
            unknown.append("your year of study")
        elif year in years:
            passed.append(f"open to year {year}")
        else:
            failed.append("year")

    cats = scheme.get("allowed_categories")
    if cats:
        cat = (answers.get("category") or "").strip().lower()
        if not cat:
            unknown.append("your category")
        elif cat in [c.lower() for c in cats]:
            passed.append("category matches")
        else:
            failed.append("category")

    max_income = scheme.get("max_family_income")
    if max_income is not None:
        rng = resolve_range("income_range", answers.get("income_range"), ranges)
        limit = inr(max_income)
        if rng is None:
            unknown.append(f"family income under {limit}")
        elif rng[1] <= max_income:
            passed.append(f"family income within {limit}")
        elif rng[0] > max_income:
            failed.append("income")
        else:
            unknown.append(f"family income under {limit}")

    min_pct = scheme.get("min_percentage")
    if min_pct is not None:
        min_pct = float(min_pct)
        rng = resolve_range("percentage", answers.get("percentage"), ranges)
        if rng is None:
            unknown.append(f"at least {min_pct:g}% in your last exam")
        elif rng[0] >= min_pct:
            passed.append(f"marks of {min_pct:g}% or more")
        elif rng[1] <= min_pct:
            failed.append("percentage")
        else:
            unknown.append(f"at least {min_pct:g}% in your last exam")

    if failed:
        return EligibilityResult(scheme, "not_eligible", "Does not meet: " + ", ".join(failed))
    if unknown:
        return EligibilityResult(scheme, "maybe_eligible", "Please confirm " + " and ".join(unknown) + ".")
    reason = ("Meets the criteria: " + ", ".join(passed) + ".") if passed else "Open to all students."
    return EligibilityResult(scheme, "eligible", reason)


def evaluate_schemes(
    schemes: list[dict], answers: dict[str, str], ranges: dict[str, dict[str, str]] | None = None
) -> list[EligibilityResult]:
    """Eligible first, then maybe. Not-eligible schemes are never shown."""
    results = [check_scheme(s, answers, ranges) for s in schemes]
    order = {"eligible": 0, "maybe_eligible": 1}
    shown = [r for r in results if r.status in order]
    return sorted(shown, key=lambda r: order[r.status])
