# Student support chatbot: backend

FastAPI + LangChain + Postgres/pgvector, LLM: Google Gemini (AI Studio free tier).
Implements SRS sections 4, 5, 8, 10 and 11. The data contract is the
**Data Models and Mock Data Guide** in the repo root; backend-specific notes are in
[`docs/CONTRACT.md`](docs/CONTRACT.md).

## Run it

```bash
cd backend
uv sync
cp .env.example .env          # fill in DATABASE_URL and GOOGLE_API_KEY
uv run python scripts/list_models.py gemini-3.5-flash-lite   # check the key + model name
uv run python scripts/dev_seed.py --yes   # dev only: schema + small fixture data (WIPES tables)
uv run uvicorn app.main:app --reload --port 8000 --loop asyncio:SelectorEventLoop
```

`--loop asyncio:SelectorEventLoop` is needed on Windows (psycopg async cannot use
Windows' default Proactor loop). It is harmless on Linux/macOS.

Check: `curl localhost:8000/api/health` should give `{"status":"ok", ...}`, plus a
`content_warnings` list if `content/taxonomy.toml` and the seeded data disagree.
`/api/health?deep=true` also makes one real call per LLM model. Docs: http://localhost:8000/docs

The first answer after a fresh install downloads the embedding model (~70 MB) into
`.fastembed_cache/`. After that it works offline.

## Change what the bot says, without touching code

Everything user-facing lives in [`content/`](content/). Edit and restart the server.

| File | What it controls |
|---|---|
| `content/bot.toml` | product name, every fixed message, chip labels/values, crisis texts |
| `content/taxonomy.toml` | domains, sub-categories (labels + hints for the router), info topics, special flows (handoffs, scheme check, hostels, specialists), value ranges, department aliases |
| `content/safety.toml` | crisis / medical-emergency / prompt-injection keyword patterns, offline helpline list |
| `content/prompts/*.md` | the three system prompts (router, safety, reply); see `content/prompts/README.md` |

Contacts, rules, questions, schemes, dates and timetables come from the database
(seeded by the data team), never from code.

## LLM setup

The backend uses `GOOGLE_API_KEY` from `.env` when it has a value. If that entry is
empty or missing, it uses `GOOGLE_API_KEY` from the process environment.

Three jobs per message: **safety** check and **router** in parallel, then **reply**.
Each job has its own model (`ROUTER_MODEL`, `SAFETY_MODEL`, `REPLY_MODEL`), because the
free-tier quota (~15 requests/minute) is counted per model. If a model returns 429
(quota), 503 (overloaded) or fails, the same request goes to the next model in
`FALLBACK_MODELS`, then to the optional OpenAI-compatible `BACKUP_*` provider. Only
errors where a retry can help (bad JSON, timeout) are retried on the same model.

The router answers into a strict schema built from `taxonomy.toml` (enums for domain
and sub-category), and the backend re-checks every value, so an invented
sub-category or slot value is dropped and the bot asks instead.

## Guardrails

- Crisis keywords are checked before anything else, offline, and the crisis card works
  even with the database down. A second LLM safety check catches indirect messages.
- Prompt-injection phrases ("ignore previous instructions", "reveal your prompt") never
  reach the LLM: the student gets the Helpdesk card.
- Contacts are chosen by `routing_rules`, never by the LLM. The reply LLM only sees
  names and roles; any phone number, email, URL or markdown it writes is stripped, and
  a template reply is used if its output looks unsafe.
- Prompts forbid diagnosis, medicine, promises, personal data and off-topic help.

## Test it

| Command | What it checks | Needs |
|---|---|---|
| `uv run pytest tests/unit` | crisis/injection keywords, content files, guardrails, slots, rules, eligibility, LLM wiring | nothing |
| `uv run pytest` | + integration tests: SRS conversations, all 4 endpoints, rate limit, CORS, demo mode, RAG | `TEST_DATABASE_URL` |
| `uv run python -m tests.eval.run_eval` | the SRS test messages with the **real LLM**: domain accuracy, crisis 5x, latency | seeded `DATABASE_URL`, `GOOGLE_API_KEY` |

Integration tests use a scripted `FakeLLM` (see `tests/conftest.py`) against
`tests/fixtures/test_data.sql`, so they test our logic, not the model.
Lint: `uvx ruff check .`

## How a message flows

```
POST /api/chat
  └─ Pipeline.handle()                        app/pipeline/orchestrator.py
       1. keyword guardrails (instant)        crisis.py + content/safety.toml
       2. crisis path / chips (no LLM)        I'm safe, Start over, quick-reply answers
       3. safety LLM  ‖  router LLM            core/llm.py (run in parallel)
       4. follow-up?  slots.py  -> slot_definitions
          info?       info.py   -> key_dates / exam_schedule / timetables
          answer      rules.py  -> routing_rules -> contacts (Postgres only)
                      eligibility.py -> schemes, retrieval.py -> kb_chunks (pgvector)
       5. reply LLM writes the sentence; text.py strips any phone/email/URL;
          template fallback if the LLM fails
```

| Folder | What's in it |
|---|---|
| `app/api` | routes + request/response models (the frontend contract) |
| `app/core` | settings, content loader, LLM chains, startup checks, rate limiter, demo cache |
| `app/db` | connection pool and every SQL query (`repo.py`) |
| `app/pipeline` | the conversation logic |
| `content/` | bot texts, taxonomy, safety patterns, prompts |
| `db/schema.sql` | the schema from the data guide |
| `tests/` | unit, integration (real DB), eval (real LLM) |

## Demo mode (NFR-05)

1. `DEMO_MODE=record`, then run the rehearsed conversations + the crisis message once.
   Replies are saved to `demo_cache.json` (git-ignored).
2. `DEMO_MODE=replay`: the same messages return the saved replies with no LLM, no
   database and no internet. Anything else goes to the live pipeline.
