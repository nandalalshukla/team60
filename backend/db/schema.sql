-- Database schema: copied verbatim from the data guide (section 2).
-- Re-runnable: the DROP below wipes every table first (the seed script refills them).
-- Needs PostgreSQL 16 with the vector extension (Neon has it).

DROP TABLE IF EXISTS messages, sessions, kb_chunks, helplines, health_providers, nearby_hostels,
    timetables, exam_schedule, key_dates, schemes, slot_definitions, routing_rules, contacts,
    departments CASCADE;

CREATE EXTENSION IF NOT EXISTS vector;
-- pgcrypto is not needed: gen_random_uuid() is built into PostgreSQL 13+.

-- Reference data ---------------------------------------------

CREATE TABLE departments (
  id            TEXT PRIMARY KEY,              -- dept_comp
  code          TEXT UNIQUE NOT NULL,          -- comp
  name          TEXT NOT NULL,                 -- Computer Engineering
  building      TEXT
);

CREATE TABLE contacts (
  id              TEXT PRIMARY KEY,            -- c_fin_accounts_officer
  name            TEXT NOT NULL,
  role            TEXT NOT NULL,
  department      TEXT NOT NULL,               -- display name, e.g. Accounts Section
  dept_code       TEXT REFERENCES departments(code),  -- only for academic contacts
  domain          TEXT NOT NULL CHECK (domain IN
                  ('health','mental_wellbeing','finance','academics',
                   'accommodation','general','emergency')),
  phone           TEXT NOT NULL,
  email           TEXT,
  office_location TEXT,
  hours           TEXT,
  what_to_bring   TEXT,
  is_emergency    BOOLEAN NOT NULL DEFAULT FALSE,
  updated_at      DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE routing_rules (
  id               TEXT PRIMARY KEY,           -- r_acc_07
  domain           TEXT NOT NULL,
  sub_category     TEXT NOT NULL,
  condition        JSONB NOT NULL DEFAULT '{}',  -- slots that must match
  contact_ids      TEXT[] NOT NULL,            -- in display order
  escalation_level INT NOT NULL DEFAULT 1,     -- 1 = first contact, 2 = next level
  priority         INT NOT NULL DEFAULT 100,   -- lower wins when several rules match
  note             TEXT                         -- one line the reply can use
);
CREATE INDEX idx_rules_lookup ON routing_rules (domain, sub_category);

CREATE TABLE slot_definitions (
  domain        TEXT NOT NULL,
  sub_category  TEXT NOT NULL,
  slot_name     TEXT NOT NULL,
  question_text TEXT NOT NULL,
  quick_replies JSONB NOT NULL DEFAULT '[]',   -- [{"label":"Block C","value":"C"}]
  required      BOOLEAN NOT NULL DEFAULT TRUE,
  ask_order     INT NOT NULL,
  PRIMARY KEY (domain, sub_category, slot_name)
);

CREATE TABLE schemes (
  id                 TEXT PRIMARY KEY,         -- s_merit_means
  name               TEXT NOT NULL,
  type               TEXT NOT NULL CHECK (type IN ('scholarship','loan','fee_waiver','installment','grant')),
  benefit            TEXT NOT NULL,
  max_family_income  INT,                      -- NULL = no income limit
  min_percentage     NUMERIC(5,2),             -- NULL = no marks limit
  allowed_categories TEXT[],                   -- NULL = all categories
  allowed_years      INT[],                    -- NULL = all years
  deadline           DATE,
  documents_needed   TEXT,
  apply_contact_id   TEXT REFERENCES contacts(id),
  updated_at         DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE key_dates (
  id          TEXT PRIMARY KEY,                -- d_fee_01
  title       TEXT NOT NULL,
  type        TEXT NOT NULL CHECK (type IN ('exam','fee','holiday','revaluation','admission','event')),
  date        DATE NOT NULL,
  end_date    DATE,                            -- for ranges like exam weeks
  details     TEXT,
  applies_to  TEXT NOT NULL DEFAULT 'all',     -- all, year_1, dept_comp, etc.
  updated_at  DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE exam_schedule (
  id          SERIAL PRIMARY KEY,
  dept_code   TEXT NOT NULL REFERENCES departments(code),
  year        INT NOT NULL,
  semester    INT NOT NULL,
  subject     TEXT NOT NULL,
  exam_date   DATE NOT NULL,
  start_time  TIME NOT NULL,
  end_time    TIME NOT NULL,
  venue       TEXT
);

CREATE TABLE timetables (
  id          SERIAL PRIMARY KEY,
  dept_code   TEXT NOT NULL REFERENCES departments(code),
  year        INT NOT NULL,
  division    TEXT NOT NULL,
  day         TEXT NOT NULL CHECK (day IN ('Mon','Tue','Wed','Thu','Fri','Sat')),
  start_time  TIME NOT NULL,
  end_time    TIME NOT NULL,
  subject     TEXT NOT NULL,
  faculty     TEXT,
  room        TEXT
);

CREATE TABLE nearby_hostels (
  id           TEXT PRIMARY KEY,               -- h_03
  name         TEXT NOT NULL,
  gender       TEXT NOT NULL CHECK (gender IN ('boys','girls','any')),
  distance_km  NUMERIC(4,1) NOT NULL,
  rent_min     INT NOT NULL,                   -- per month, rupees
  rent_max     INT NOT NULL,
  facilities   TEXT,
  phone        TEXT NOT NULL,
  maps_url     TEXT NOT NULL
);

CREATE TABLE health_providers (
  id           TEXT PRIMARY KEY,               -- hp_05
  name         TEXT NOT NULL,
  specialty    TEXT NOT NULL,                  -- general, orthopaedic, dermatology, eye, dental, ent
  type         TEXT NOT NULL CHECK (type IN ('campus','tie_up_hospital','clinic')),
  distance_km  NUMERIC(4,1) NOT NULL,
  phone        TEXT NOT NULL,
  hours        TEXT,
  maps_url     TEXT,
  student_note TEXT                            -- e.g. 20% discount with ID card
);

CREATE TABLE helplines (
  id             TEXT PRIMARY KEY,
  name           TEXT NOT NULL,
  number         TEXT NOT NULL,
  available      TEXT NOT NULL,                -- 24x7
  scope          TEXT NOT NULL CHECK (scope IN ('campus','national')),
  show_for       TEXT NOT NULL DEFAULT 'crisis', -- crisis, ragging, medical
  display_order  INT NOT NULL,
  is_real        BOOLEAN NOT NULL DEFAULT FALSE  -- TRUE only for verified national numbers
);

-- Knowledge base (RAG) ---------------------------------------

CREATE TABLE kb_chunks (
  id            SERIAL PRIMARY KEY,
  domain        TEXT NOT NULL,
  source_title  TEXT NOT NULL,
  source_file   TEXT NOT NULL,
  chunk_index   INT NOT NULL,
  content       TEXT NOT NULL,
  embedding     vector(384) NOT NULL
);
CREATE INDEX idx_kb_domain ON kb_chunks (domain);
CREATE INDEX idx_kb_embedding ON kb_chunks USING hnsw (embedding vector_cosine_ops);

-- Anonymous chat state ---------------------------------------

CREATE TABLE sessions (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_active_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  state           JSONB NOT NULL DEFAULT '{}'   -- current domain, sub_category, filled slots, questions asked
);

CREATE TABLE messages (
  id          BIGSERIAL PRIMARY KEY,
  session_id  UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  role        TEXT NOT NULL CHECK (role IN ('student','bot')),
  content     TEXT NOT NULL,
  reply_type  TEXT,
  domain      TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_messages_session ON messages (session_id, created_at);
