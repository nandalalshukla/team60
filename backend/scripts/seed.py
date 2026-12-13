"""Load the mock data (mockdata/tables/*.csv + mockdata/kb/**/*.md) into the database.

    uv run python scripts/seed.py --check          # validate the files only, touches no database
    uv run python scripts/seed.py --yes            # WIPE DATABASE_URL, load everything, validate
    uv run python scripts/seed.py --yes --url URL  # same, into another database (e.g. a local one)

Steps:
  1. check the CSVs + KB against content/taxonomy.toml (things Postgres cannot check:
     rule contact ids, rule conditions vs. chip values, ranges, flow contacts, ...)
  2. recreate the schema (db/schema.sql) and COPY each CSV in foreign-key order;
     Postgres itself then enforces types, enums (CHECK) and foreign keys
  3. split each KB doc on its '## ' headings, embed each chunk with fastembed
     (same model the retriever uses for queries) and insert into kb_chunks
  4. run the backend's own startup check (what /api/health reports)

Problems (would break a chat flow) stop the seed; warnings are printed only.
"""

import argparse
import asyncio
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import psycopg

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app.core.config import get_settings  # noqa: E402
from app.core.content import load_content  # noqa: E402
from app.pipeline.eligibility import evaluate_schemes  # noqa: E402

DATA = BACKEND.parent / "mockdata"
TABLES, KB = DATA / "tables", DATA / "kb"
# parents before children, so foreign keys are satisfied while copying
ORDER = ["departments", "contacts", "routing_rules", "slot_definitions", "schemes", "key_dates",
         "exam_schedule", "timetables", "nearby_hostels", "health_providers", "helplines"]
DEMO_DAY = date(2026, 12, 15)
CONTACT_DETAILS = re.compile(r"\+?\d[\d \-]{6,}\d|[\w.+-]+@[\w-]+\.\w")


def read(name: str) -> list[dict]:
    with (TABLES / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def pg_array(value: str) -> list[str]:
    """'{a,b}' (Postgres array literal used in the CSVs) -> ['a', 'b']"""
    return [v for v in value.strip("{}").split(",") if v]


# ================================================================ 1. KB chunks

def kb_chunks() -> list[dict]:
    """One chunk per '## ' section. The heading is kept as the chunk's first line, so the
    chunk still makes sense on its own (for search and for the reply LLM)."""
    chunks = []
    for md in sorted(KB.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        title = re.search(r"^# (.+)$", text, re.M)
        sections = re.split(r"(?m)^## ", text)[1:]
        for i, section in enumerate(sections):
            heading, _, body = section.partition("\n")
            chunks.append({
                "domain": md.parent.name,
                "source_title": title[1].strip() if title else md.stem,
                "source_file": md.relative_to(KB).as_posix(),
                "chunk_index": i,
                "content": f"{heading.strip()}\n{' '.join(body.split())}",
            })
    return chunks


# ================================================================ 2. cross-checks

def validate(content) -> tuple[list[str], list[str]]:
    tax, flows = content.taxonomy, content.taxonomy.flows
    problems, warnings = [], []
    contacts = {r["id"]: r for r in read("contacts")}
    slots, rules = read("slot_definitions"), read("routing_rules")

    # chip values offered for each (domain, sub_category, slot); None = free text
    chip_values: dict[tuple, dict] = defaultdict(dict)
    for s in slots:
        values = {q["value"] for q in json.loads(s["quick_replies"] or "[]")}
        chip_values[(s["domain"], s["sub_category"])][s["slot_name"]] = values or None

    # --- taxonomy <-> data
    for d, sub in sorted({(r["domain"], r["sub_category"]) for r in slots + rules}):
        if not tax.has(d, sub):
            problems.append(f"{d}.{sub} is used in the CSVs but missing from taxonomy.toml")
    for d, dom in tax.domains.items():
        for sub in dom.sub_categories:
            if not any((r["domain"], r["sub_category"]) == (d, sub) for r in rules):
                problems.append(f"no routing rule for {d}.{sub}")

    # --- routing rules
    by_sub = defaultdict(list)
    for r in rules:
        by_sub[(r["domain"], r["sub_category"])].append(r)
        ids = pg_array(r["contact_ids"])
        problems += [f"{r['id']}: contact '{c}' is not in contacts.csv" for c in ids if c not in contacts]
        if len(ids) > flows.max_contacts:
            warnings.append(f"{r['id']}: lists {len(ids)} contacts, only {flows.max_contacts} are shown")
        asked = chip_values.get((r["domain"], r["sub_category"]), {})
        for slot, value in json.loads(r["condition"] or "{}").items():
            if slot not in asked:
                problems.append(f"{r['id']}: condition on '{slot}', which {r['domain']}.{r['sub_category']} never asks")
            elif asked[slot] is not None and str(value) not in asked[slot]:
                problems.append(f"{r['id']}: {slot}={value} is not a chip value {sorted(asked[slot])}")
    for (d, sub), rs in sorted(by_sub.items()):
        first = min(int(r["escalation_level"]) for r in rs)
        if not any(json.loads(r["condition"] or "{}") == {} and int(r["escalation_level"]) == first for r in rs):
            warnings.append(f"{d}.{sub}: no {{}} catch-all rule at level {first} (a skipped question ends in Helpdesk)")

    # --- follow-up questions
    for (d, sub) in chip_values:
        mine = [s for s in slots if (s["domain"], s["sub_category"]) == (d, sub)]
        orders = [int(s["ask_order"]) for s in mine]
        if len(orders) != len(set(orders)):
            problems.append(f"{d}.{sub}: two questions share an ask_order")
        required = [s for s in mine if s["required"] == "true"]
        if len(required) > flows.max_followups and f"{d}.{sub}" not in flows.uncapped:
            problems.append(f"{d}.{sub}: {len(required)} required questions, only {flows.max_followups} are asked")

    # --- values the backend maps itself (taxonomy.toml [ranges], specialists, flow contacts)
    for slot in ("income_range", "budget"):
        used = set().union(*(v[slot] for v in chip_values.values() if v.get(slot)))
        missing = used - set(tax.ranges.get(slot, {}))
        if missing:
            problems.append(f"{slot} chip values with no range in taxonomy.toml: {sorted(missing)}")
    specialties = {r["specialty"] for r in read("health_providers")}
    for chip, spec in flows.specialists.map.items():
        if spec not in specialties:
            problems.append(f"specialist '{chip}' -> '{spec}' matches no health_providers.specialty")
    flow_ids = [*flows.wellbeing_contacts.concern, *flows.wellbeing_contacts.after_safe,
                *(i for ids in flows.always_include.values() for i in ids)]
    problems += [f"taxonomy.toml [flows] contact '{c}' is not in contacts.csv" for c in flow_ids if c not in contacts]

    # --- contacts
    shown = {c for r in rules for c in pg_array(r["contact_ids"])} | set(flow_ids)
    shown |= {s["apply_contact_id"] for s in read("schemes")}
    for c in contacts.values():
        if not c["phone"]:
            problems.append(f"{c['id']}: no phone number")
        if c["is_emergency"] != "true" and not c["what_to_bring"]:
            warnings.append(f"{c['id']}: no what_to_bring")
    unused = sorted(set(contacts) - shown)
    if unused:
        warnings.append(f"contacts no rule ever shows: {unused}")

    # --- demo scenarios (SRS test messages)
    schemes = [{**s,
                "max_family_income": int(s["max_family_income"]) if s["max_family_income"] else None,
                "min_percentage": float(s["min_percentage"]) if s["min_percentage"] else None,
                "allowed_categories": pg_array(s["allowed_categories"]) or None,
                "allowed_years": [int(y) for y in pg_array(s["allowed_years"])] or None}
               for s in read("schemes")]
    demo = evaluate_schemes(schemes, {"year": "1", "category": "general", "income_range": "2l_4l",
                                      "percentage": "78"}, tax.ranges)
    if sum(m.status == "eligible" for m in demo) < 3:
        problems.append("the demo student (1st year, general, 2-4 lakh, 78%) matches fewer than 3 schemes")
    problems += [f"{s['id']}: deadline before the demo" for s in read("schemes")
                 if s["deadline"] and date.fromisoformat(s["deadline"]) < DEMO_DAY]
    if sum(h["gender"] == "girls" and int(h["rent_min"]) < 6000 for h in read("nearby_hostels")) < 2:
        problems.append("fewer than 2 girls' PGs under Rs 6,000 (test message 17)")
    if sum(date.fromisoformat(d["date"]) >= DEMO_DAY for d in read("key_dates")) < 3:
        problems.append("fewer than 3 key dates after the demo day")
    for e in read("exam_schedule"):
        day = date.fromisoformat(e["exam_date"])
        if day.weekday() == 6:
            problems.append(f"exam on a Sunday: {e['dept_code']} year {e['year']} {e['subject']} {day}")
        if int(e["semester"]) not in (2 * int(e["year"]) - 1, 2 * int(e["year"])):
            problems.append(f"exam semester {e['semester']} does not fit year {e['year']}: {e['subject']}")
    crisis = [h for h in read("helplines") if h["show_for"] == "crisis"]
    if len(crisis) < 3:
        problems.append("fewer than 3 crisis helplines")

    # --- KB
    for md in KB.rglob("*.md"):
        name = md.relative_to(KB).as_posix()
        if md.parent.name not in tax.domains:
            problems.append(f"KB folder '{md.parent.name}' is not a domain in taxonomy.toml")
        text = md.read_text(encoding="utf-8")
        if CONTACT_DETAILS.search(text):
            problems.append(f"KB {name}: has a phone number or email (contacts must come from contacts.csv)")
        words = len(text.split())
        if not 200 <= words <= 500:
            warnings.append(f"KB {name}: {words} words (guide: 200 to 500)")
    return problems, warnings


# ================================================================ 3. load

def load(url: str, chunks: list[dict]) -> None:
    from app.pipeline.retrieval import FastEmbedEmbeddings

    s = get_settings()
    vectors = FastEmbedEmbeddings(s.embedding_model, s.embedding_cache_dir).embed_documents(
        [f"{c['source_title']}: {c['content']}" for c in chunks])  # title adds context to the vector
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute((BACKEND / "db/schema.sql").read_text(encoding="utf-8"))
        for table in ORDER:
            path = TABLES / f"{table}.csv"
            columns = next(csv.reader(path.open(encoding="utf-8")))
            with conn.cursor().copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT csv, HEADER true)") as cp:
                cp.write(path.read_bytes())
            print(f"  {table:18} {len(read(table)):4} rows")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO kb_chunks (domain, source_title, source_file, chunk_index, content, embedding)"
                " VALUES (%(domain)s, %(source_title)s, %(source_file)s, %(chunk_index)s, %(content)s, %(embedding)s::vector)",
                [{**c, "embedding": "[" + ",".join(f"{x:.6f}" for x in v) + "]"} for c, v in zip(chunks, vectors, strict=True)],
            )
        print(f"  {'kb_chunks':18} {len(chunks):4} chunks from {len({c['source_file'] for c in chunks})} documents")


async def startup_check(url: str, content) -> list[str]:
    from app.core.checks import content_warnings
    from app.db.pool import make_pool
    from app.db.repo import Repo

    pool = make_pool(url)
    await pool.open()
    try:
        return await content_warnings(content, Repo(pool))
    finally:
        await pool.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate the files only")
    ap.add_argument("--yes", action="store_true", help="confirm wiping the database")
    ap.add_argument("--url", help="database to load (default: DATABASE_URL from .env)")
    args = ap.parse_args()

    content = load_content(get_settings().content_dir)
    problems, warnings = validate(content)
    chunks = kb_chunks()
    print(f"Checked {len(ORDER)} tables and {len({c['source_file'] for c in chunks})} KB documents.")
    for w in warnings:
        print(f"  warning: {w}")
    for p in problems:
        print(f"  PROBLEM: {p}")
    if problems:
        sys.exit(f"{len(problems)} problem(s): fix the data before seeding.")
    if args.check:
        return
    if not args.yes:
        sys.exit("This wipes every table in the database. Re-run with --yes to continue.")
    url = args.url or get_settings().database_url
    if not url:
        sys.exit("DATABASE_URL is not set in .env")

    print("Loading:")
    load(url, chunks)
    left = asyncio.run(startup_check(url, content), loop_factory=asyncio.SelectorEventLoop)
    print("Backend startup check:", "ok" if not left else "")
    for w in left:
        print(f"  warning: {w}")
    print("Done. Restart the backend so it picks up the new data.")


if __name__ == "__main__":
    main()
