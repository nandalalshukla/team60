"""Simple info answers (SRS 6.8): exam dates, fee deadlines, timetables, office hours.

These replies are built from templates, not by the LLM, so a date or time can
never be made up: every value comes straight from a table row.
Departments come from the departments table; extra spellings students type
("computer engg", "cse") come from [department_aliases] in taxonomy.toml.
"""

import re
from datetime import date, time, timedelta

from app.pipeline.text import fmt_date, normalize

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def match_department(text: str | None, departments: list[dict], aliases: dict[str, list[str]]) -> str | None:
    """Return a department *code* ('comp') from a code, full name or alias."""
    if not text:
        return None
    t = normalize(text)
    tokens = set(t.split())
    for d in departments:
        if t == d["code"] or normalize(d["name"]) in t or d["code"] in tokens:
            return d["code"]
    for code, words in aliases.items():
        for w in words:
            w = normalize(w)
            if (" " in w and w in t) or w in tokens:
                return code
    return None


def match_number(text: str | None, word: str) -> int | None:
    """'sem 3', 'semester 3', '3rd sem', 'year 2', '2nd year', or a bare '3'."""
    if not text:
        return None
    t = normalize(text)
    for pat in (rf"{word}\w*\s*(\d)", rf"(\d)(?:st|nd|rd|th)?\s*{word}"):
        if m := re.search(pat, t):
            return int(m[1])
    if m := re.fullmatch(r"(\d)(?:st|nd|rd|th)?", t):
        return int(m[1])
    return None


def match_division(text: str | None) -> str | None:
    if not text:
        return None
    if m := re.search(r"\bdiv\w*\s*([a-z])\b", normalize(text)):
        return m[1].upper()
    t = text.strip()
    return t.upper() if re.fullmatch(r"[A-Za-z]", t) else None


def match_day(text: str | None) -> str | None:
    t = normalize(text or "")
    for short, full in zip(DAYS, DAY_NAMES, strict=True):
        if full.lower() in t or t == short.lower():
            return short
    return None


def semester_to_year(semester: int) -> int:
    """Semesters 1-2 are year 1, 3-4 year 2, ..."""
    return (semester + 1) // 2


def extract_params(message: str, router_params: dict[str, str], departments: list[dict], aliases: dict) -> dict[str, str]:
    """Combine what the router extracted with a regex pass over the message."""
    p = {k: str(v) for k, v in (router_params or {}).items() if v}
    out: dict[str, str] = {}
    if dept := match_department(p.get("department"), departments, aliases) or match_department(message, departments, aliases):
        out["department"] = dept
    if sem := match_number(p.get("semester"), "sem") or match_number(message, "sem"):
        out["semester"] = str(sem)
    if year := match_number(p.get("year"), "year") or match_number(message, "year"):
        out["year"] = str(year)
    elif sem:
        out["year"] = str(semester_to_year(sem))
    if div := match_division(p.get("division")) or match_division(message):
        out["division"] = div
    if day := match_day(p.get("day")) or match_day(message):
        out["day"] = day
    if office := p.get("office") or p.get("department"):
        out["office"] = office
    return out


def fill_param(asking: str, text: str, departments: list[dict], aliases: dict) -> str | None:
    """Parse the student's answer to an info follow-up question."""
    if asking == "department":
        return match_department(text, departments, aliases)
    if asking == "year":
        n = match_number(text, "year")
        return str(n) if n else None
    return None


# ------------------------------------------------------------------ formatting


def fmt_time(t: time | str | None) -> str:
    if t is None:
        return ""
    if isinstance(t, str):
        return t
    return t.strftime("%H:%M")


def _updated(rows: list[dict]) -> str:
    dates = [r["updated_at"] for r in rows if r.get("updated_at")]
    return f" (Last updated {fmt_date(max(dates))}.)" if dates else ""


def format_key_dates(rows: list[dict]) -> str:
    parts = []
    for r in rows:
        when = fmt_date(r["date"])
        if r.get("end_date") and r["end_date"] != r["date"]:
            when += f" to {fmt_date(r['end_date'])}"
        line = f"{r['title']}: {when}."
        if r.get("details"):
            line += f" {r['details'].rstrip('.')}."
        parts.append(line)
    return " ".join(parts) + _updated(rows)


def format_exams(rows: list[dict]) -> str:
    first = rows[0]
    venue = f", {first['venue']}" if first.get("venue") else ""
    text = (
        f"Your next exam ({first['department']}, Semester {first['semester']}) is {first['subject']} on "
        f"{fmt_date(first['exam_date'])}, {fmt_time(first['start_time'])} to {fmt_time(first['end_time'])}{venue}."
    )
    if len(rows) > 1:
        rest = "; ".join(f"{r['subject']} on {fmt_date(r['exam_date'])}" for r in rows[1:])
        text += f" After that: {rest}."
    return text


def format_timetable(rows: list[dict], department: str, year: str, division: str | None, day: str) -> str:
    who = f"{department}, Year {year}" + (f", Division {division}" if division else "")
    classes = "; ".join(
        f"{fmt_time(r['start_time'])} {r['subject']}" + (f" (Room {r['room']})" if r.get("room") else "") for r in rows
    )
    return f"{who}, {DAY_NAMES[DAYS.index(day)]}: {classes}."


def format_office_hours(c: dict) -> str:
    where = f" at {c['office_location']}" if c.get("office_location") else ""
    hours = c.get("hours") or "during working hours"
    return f"The {c['department']} ({c['role']}) is open {hours}{where}."


def next_teaching_day(today: date, days_with_classes: list[str]) -> str:
    for offset in range(7):
        d = DAYS[(today + timedelta(days=offset)).weekday()]
        if d in days_with_classes:
            return d
    return DAYS[today.weekday()]
