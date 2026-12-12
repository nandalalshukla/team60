"""Every SQL query the backend runs, in one place (schema: backend/db/schema.sql).

Contact details are only ever read here, from Postgres: this is the
"step 4 keeps the bot honest" part of the architecture (SRS 4.2).
"""

import time
from datetime import date
from uuid import UUID

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from app.pipeline.rules import Rule
from app.pipeline.slots import SlotDef
from app.pipeline.state import ConversationState, Turn

CONTACT_COLS = "id, name, role, department, domain, phone, email, office_location, hours, what_to_bring, is_emergency"
ROLE_TO_DB = {"user": "student", "assistant": "bot"}
ROLE_FROM_DB = {v: k for k, v in ROLE_TO_DB.items()}


class Repo:
    def __init__(self, pool: AsyncConnectionPool, cache_ttl: float = 60.0):
        self.pool = pool
        self._cache: dict[str, tuple[float, object]] = {}
        self._ttl = cache_ttl

    async def _all(self, sql: str, params: tuple | dict = ()) -> list[dict]:
        async with self.pool.connection() as conn:
            cur = await conn.execute(sql, params)
            return await cur.fetchall() if cur.description else []

    async def _one(self, sql: str, params: tuple | dict = ()) -> dict | None:
        rows = await self._all(sql, params)
        return rows[0] if rows else None

    async def _cached(self, name: str, loader):
        """Reference data changes only on reseed: keep it for a minute."""
        hit = self._cache.get(name)
        if hit and time.monotonic() - hit[0] < self._ttl:
            return hit[1]
        value = await loader()
        self._cache[name] = (time.monotonic(), value)
        return value

    async def ping(self) -> bool:
        return (await self._one("SELECT 1 AS ok"))["ok"] == 1

    # ------------------------------------------------------------ sessions

    async def create_session(self) -> UUID:
        return (await self._one("INSERT INTO sessions DEFAULT VALUES RETURNING id"))["id"]

    async def load_state(self, session_id: UUID) -> ConversationState:
        """Load the session's state, creating the session if it doesn't exist yet."""
        row = await self._one(
            """INSERT INTO sessions (id) VALUES (%s)
               ON CONFLICT (id) DO UPDATE SET last_active_at = now()
               RETURNING state""",
            (session_id,),
        )
        return ConversationState.model_validate(row["state"] or {})

    async def save_state(self, session_id: UUID, state: ConversationState) -> None:
        await self._all(
            "UPDATE sessions SET state = %s, last_active_at = now() WHERE id = %s",
            (Jsonb(state.model_dump(mode="json")), session_id),
        )

    async def delete_session(self, session_id: UUID) -> bool:
        return await self._one("DELETE FROM sessions WHERE id = %s RETURNING id", (session_id,)) is not None

    async def delete_expired_sessions(self, ttl_hours: int) -> int:
        rows = await self._all(
            "DELETE FROM sessions WHERE last_active_at < now() - make_interval(hours => %s) RETURNING id",
            (ttl_hours,),
        )
        return len(rows)

    async def add_message(
        self, session_id: UUID, role: str, content: str, domain: str | None, reply_type: str | None = None
    ) -> None:
        await self._all(
            "INSERT INTO messages (session_id, role, content, reply_type, domain) VALUES (%s, %s, %s, %s, %s)",
            (session_id, ROLE_TO_DB[role], content, reply_type, domain),
        )

    async def recent_messages(self, session_id: UUID, limit: int) -> list[Turn]:
        rows = await self._all(
            """SELECT role, content FROM (
                   SELECT role, content, id FROM messages WHERE session_id = %s ORDER BY id DESC LIMIT %s
               ) recent ORDER BY id""",
            (session_id, limit),
        )
        return [Turn(role=ROLE_FROM_DB[r["role"]], content=r["content"]) for r in rows]

    # ------------------------------------------------------------ reference data (cached)

    async def slot_catalog(self) -> list[SlotDef]:
        async def load():
            rows = await self._all("SELECT * FROM slot_definitions ORDER BY domain, sub_category, ask_order")
            return [SlotDef.from_row(r) for r in rows]

        return await self._cached("slots", load)

    async def slot_defs(self, domain: str, sub_category: str) -> list[SlotDef]:
        return [d for d in await self.slot_catalog() if d.domain == domain and d.sub_category == sub_category]

    async def departments(self) -> list[dict]:
        return await self._cached("departments", lambda: self._all("SELECT code, name FROM departments ORDER BY name"))

    # ------------------------------------------------------------ contacts & rules

    async def rules_for(self, domain: str, sub_category: str) -> list[Rule]:
        rows = await self._all(
            "SELECT * FROM routing_rules WHERE domain = %s AND sub_category = %s", (domain, sub_category)
        )
        return [Rule.from_row(r) for r in rows]

    async def contacts_by_ids(self, ids: list[str]) -> list[dict]:
        """Returned in the same order as `ids` (rule priority order)."""
        if not ids:
            return []
        rows = await self._all(f"SELECT {CONTACT_COLS} FROM contacts WHERE id = ANY(%s)", (list(ids),))
        by_id = {r["id"]: r for r in rows}
        return [by_id[i] for i in ids if i in by_id]

    async def contacts_by_office(self, office: str) -> list[dict]:
        like = f"%{office}%"
        return await self._all(
            f"""SELECT {CONTACT_COLS} FROM contacts
                WHERE (department ILIKE %s OR role ILIKE %s OR name ILIKE %s) AND NOT is_emergency
                ORDER BY id LIMIT 3""",
            (like, like, like),
        )

    async def emergency_contacts(self) -> list[dict]:
        return await self._all(
            f"SELECT {CONTACT_COLS} FROM contacts WHERE is_emergency AND domain IN ('emergency', 'health') ORDER BY domain, id"
        )

    async def helplines(self, show_for: str) -> list[dict]:
        """Unverified national numbers (is_real = false) are never shown (data guide 4.7)."""
        return await self._all(
            """SELECT id, name, number, available, scope FROM helplines
               WHERE show_for = %s AND (scope = 'campus' OR is_real)
               ORDER BY display_order""",
            (show_for,),
        )

    # ------------------------------------------------------------ finance & places

    async def schemes(self) -> list[dict]:
        return await self._all("SELECT * FROM schemes ORDER BY id")

    async def nearby_hostels(self, gender: str | None, budget_max: float | None, limit: int = 3) -> list[dict]:
        return await self._all(
            """SELECT * FROM nearby_hostels
               WHERE (%(g)s::text IS NULL OR %(g)s = 'any' OR gender IN ('any', %(g)s))
                 AND (%(b)s::numeric IS NULL OR rent_min <= %(b)s)
               ORDER BY distance_km LIMIT %(n)s""",
            {"g": gender, "b": budget_max, "n": limit},
        )

    async def health_providers(self, specialty: str, limit: int = 3) -> list[dict]:
        return await self._all(
            "SELECT * FROM health_providers WHERE specialty ILIKE %s ORDER BY distance_km LIMIT %s",
            (f"%{specialty}%", limit),
        )

    # ------------------------------------------------------------ simple info

    async def key_dates(self, kind: str, today: date, limit: int = 2) -> list[dict]:
        rows = await self._all(
            """SELECT * FROM key_dates WHERE type = %s AND coalesce(end_date, date) >= %s
               ORDER BY date LIMIT %s""",
            (kind, today, limit),
        )
        if rows:
            return rows
        # Nothing upcoming: the most recent one is better than nothing.
        return await self._all("SELECT * FROM key_dates WHERE type = %s ORDER BY date DESC LIMIT 1", (kind,))

    async def exam_schedule_groups(self) -> int:
        row = await self._one("SELECT count(DISTINCT (dept_code, year)) AS n FROM exam_schedule")
        return row["n"]

    async def exam_schedule(self, dept_code: str | None, year: int | None, semester: int | None, today: date) -> list[dict]:
        return await self._all(
            """SELECT e.*, d.name AS department FROM exam_schedule e JOIN departments d ON d.code = e.dept_code
               WHERE (%(d)s::text IS NULL OR e.dept_code = %(d)s)
                 AND (%(y)s::int IS NULL OR e.year = %(y)s)
                 AND (%(s)s::int IS NULL OR e.semester = %(s)s)
                 AND e.exam_date >= %(t)s
               ORDER BY e.exam_date, e.start_time LIMIT 3""",
            {"d": dept_code, "y": year, "s": semester, "t": today},
        )

    async def timetable(self, dept_code: str, year: int, division: str | None, day: str) -> list[dict]:
        return await self._all(
            """SELECT * FROM timetables
               WHERE dept_code = %(d)s AND year = %(y)s AND day = %(day)s
                 AND (%(v)s::text IS NULL OR division ILIKE %(v)s)
               ORDER BY start_time""",
            {"d": dept_code, "y": year, "v": division, "day": day},
        )

    async def timetable_days(self, dept_code: str, year: int) -> list[str]:
        rows = await self._all("SELECT DISTINCT day FROM timetables WHERE dept_code = %s AND year = %s", (dept_code, year))
        return [r["day"] for r in rows]

    # ------------------------------------------------------------ RAG

    async def kb_search(self, embedding: list[float], domain: str | None, k: int = 4) -> list[dict]:
        """Nearest chunks by cosine distance (pgvector's <=> operator)."""
        vec = "[" + ",".join(f"{x:.6f}" for x in embedding) + "]"
        return await self._all(
            """SELECT id, domain, source_title, content, embedding <=> %(v)s::vector AS distance
               FROM kb_chunks
               WHERE (%(d)s::text IS NULL OR domain = %(d)s)
               ORDER BY embedding <=> %(v)s::vector LIMIT %(k)s""",
            {"v": vec, "d": domain, "k": k},
        )

    # ------------------------------------------------------------ startup checks

    async def used_sub_categories(self) -> set[tuple[str, str]]:
        rows = await self._all(
            "SELECT DISTINCT domain, sub_category FROM routing_rules UNION SELECT DISTINCT domain, sub_category FROM slot_definitions"
        )
        return {(r["domain"], r["sub_category"]) for r in rows}

    async def existing_contact_ids(self, ids: list[str]) -> set[str]:
        rows = await self._all("SELECT id FROM contacts WHERE id = ANY(%s)", (list(ids),))
        return {r["id"] for r in rows}
