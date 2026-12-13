"""Small text helpers: normalising input and guarding LLM output (NFR-03, NFR-11)."""

import re
from datetime import date

_APOSTROPHES = str.maketrans({"’": "", "‘": "", "'": "", "`": ""})


def normalize(text: str) -> str:
    """Lowercase, drop apostrophes ("don't" -> "dont"), collapse spaces."""
    t = text.lower().translate(_APOSTROPHES)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_ABOUT = re.compile(
    r"(?:hi |hey |hello )?(?:"
    r"who (?:are|r) (?:you|u)|what are you|what(?:s| is) your name|are you (?:an? )?(?:ai|bot|human)|"
    r"introduce yourself|tell me about yourself|what can you (?:do|help (?:me )?with)|"
    r"how can you help(?: me)?|what (?:kind of )?(?:help|support) do you (?:offer|provide)|"
    r"what (?:are|re) your (?:features|capabilities)|what is (?:sahay|this (?:app|chat))"
    r")(?: (?:and )?(?:what can you do|how can you help(?: me)?))?(?: please)?"
)


def asks_about_support(text: str) -> bool:
    return bool(_ABOUT.fullmatch(normalize(text)))


# Anything that looks like a phone number: 5+ digits with optional spaces/dashes.
_PHONE_RE = re.compile(r"\+?\d[\d \-()]{3,}\d")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_EMOJI_RE = re.compile("[\U0001f000-\U0001faff☀-➿️]")
_URL_RE = re.compile(r"(https?://|www\.)\S+", re.IGNORECASE)
_MARKDOWN_RE = re.compile(r"[*_#`>]+")


def _strip_phone(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group(0))
    return "the number on the card" if len(digits) >= 5 else m.group(0)


def sanitize_reply(text: str, max_words: int = 80) -> str:
    """Remove phones/emails/emojis the LLM should never write, then cap length.

    This is the last line of defence for "the bot never invents a contact":
    even if the prompt is ignored, no number reaches the student from the LLM.
    """
    t = _URL_RE.sub("", text)
    t = _EMAIL_RE.sub("the email on the card", t)
    t = _PHONE_RE.sub(_strip_phone, t)
    t = _EMOJI_RE.sub("", t)
    t = _MARKDOWN_RE.sub("", t)
    t = re.sub(r"\s+", " ", t).strip()

    words = t.split()
    if len(words) <= max_words:
        return t
    # Cut at the last full sentence that fits inside the word limit.
    clipped = " ".join(words[:max_words])
    end = max(clipped.rfind(". "), clipped.rfind("! "), clipped.rfind("? "))
    return clipped[: end + 1] if end > 0 else clipped + "."


def contains_contact_details(text: str) -> bool:
    if _EMAIL_RE.search(text) or _URL_RE.search(text):
        return True
    return any(len(re.sub(r"\D", "", m.group(0))) >= 5 for m in _PHONE_RE.finditer(text))


def fmt_date(d: date) -> str:
    """15 January 2027 (no leading zero, works on Windows too)."""
    return f"{d.day} {d.strftime('%B %Y')}"


def inr(amount: float | int) -> str:
    """Indian digit grouping: 600000 -> 'Rs 6,00,000'."""
    n = str(int(amount))
    if len(n) > 3:
        head, tail = n[:-3], n[-3:]
        head = ",".join(re.findall(r"\d{1,2}", head[::-1]))[::-1]
        n = f"{head},{tail}"
    return f"Rs {n}"
