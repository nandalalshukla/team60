# Backend contract

The tables, IDs, enums and Pydantic models are defined in the
**Data Models and Mock Data Guide** (repo root). This file only adds what the
frontend and the data team need to know about how the backend uses them.

## For the frontend

Base URL: `http://localhost:8000` locally. CORS allows `FRONTEND_ORIGINS` only.

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/session` | none | `{"session_id": "<uuid>"}` |
| POST | `/api/chat` | `{"session_id", "message", "selected_domain", "attachments"}` | ChatResponse (guide 3.5) |
| DELETE | `/api/session/{id}` | none | 204 |
| GET | `/api/health` | none | `{"status": "ok"\|"degraded", "database", "llm", "demo_mode", "content_warnings": []}` |

**Session:** call `POST /api/session` when the page opens and keep the id in
`sessionStorage`. If the backend restarts, the same id keeps working.

**Quick replies are objects** `{"label", "value"}`. Show `label`; when tapped, send
`value` as `message` (sending the label also works). Render `quick_replies` under the
latest bot bubble whenever it is non-empty, for every reply_type.

**Attachments** are optional. Send up to three `{ "mime_type", "data" }` objects,
with `data` containing base64 bytes and a combined decoded limit of 3 MiB. Use
`application/pdf`, `image/jpeg`, `image/png`, `image/webp`, or `text/plain`
for UTF-8 text, Markdown, and CSV. Text files can contain up to 20,000 characters
each. An attachment-only turn sends an empty `message`. Attachment data goes to
Gemini for the current turn and the file bytes are excluded from chat history.

**Domain buttons:** the welcome/clarify reply carries them as quick replies
(`{"label": "Finance", "value": "finance"}`). Tapping one sends its label or value as
`message`; `selected_domain` is optional and does not override a typed message.

**Start over:** call `DELETE /api/session/{id}`, create a new session, show the welcome.

**HTTP 429** (more than `RATE_LIMIT_PER_MINUTE` messages a minute): the body is still a
normal ChatResponse with `reply_type: "fallback"`, so show it as a bubble.

**Crisis rules:**
- Pin the crisis card when `reply_type == "crisis"` and keep it until a reply with
  another reply_type arrives (the student tapped "I'm safe").
- A *concern* reply is `reply_type: "answer"` with `crisis` set: show the card inline, not pinned.
- A health emergency is `reply_type: "answer"` whose first contact has `is_emergency: true`.
- Places (`places[]`) have `kind: "hostel" | "health"` and a `maps_url` for a Maps button.

## For the data team

- Load the schema from `backend/db/schema.sql` (copied from the guide; `pgcrypto` is not
  needed, `gen_random_uuid()` is built into PostgreSQL 13+).
- Sub-category keys, domain labels and special flows are in `backend/content/taxonomy.toml`.
  On startup (and in `/api/health`) the backend lists every mismatch it finds: a
  sub-category in the DB that the taxonomy doesn't know, a sub-category with no rule,
  or a contact id named in `[flows]` that is missing from `contacts`.
- Contact ids the backend uses by name (in `taxonomy.toml [flows]`):
  `c_mw_senior_counsellor`, `c_mw_counsellor_24x7`. The Helpdesk card comes from the
  `general.helpdesk` rule.
- Range values (`income_range`, `budget`) are mapped to numbers in
  `taxonomy.toml [ranges]`. A new range value needs a line there.
- Escalation levels: the first level that exists is step 0; each "that didn't help" moves
  one level up, capped at the top.
- At most `max_contacts` (2) rule contacts are shown, plus the 24x7 line in mental
  wellbeing and helplines with `show_for` = `ragging` / `medical` where relevant.
- `kb_chunks`: embed with fastembed `TextEmbedding("BAAI/bge-small-en-v1.5")` using
  `passage_embed(...)` (384 dims). Chunks further than `KB_MAX_DISTANCE` (0.35 cosine)
  from the question are ignored.

`backend/tests/fixtures/test_data.sql` is a small worked example of every table.
