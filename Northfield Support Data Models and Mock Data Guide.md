# Northfield Support: Data Models and Mock Data Guide

Dec 12, 2026 · @Harjap

This guide is for the data and content owner. It gives the exact database schema, the backend models, and how much mock data to create for each table, with the rules that keep the chatbot from showing wrong or made-up details. It goes with the main SRS.

## 1. Rules for all mock data

Every CSV follows the same conventions, so the seed script can load them without special cases.

### 1.1 Files and folders

```text
data/
  tables/
    departments.csv
    contacts.csv
    routing_rules.csv
    slot_definitions.csv
    schemes.csv
    key_dates.csv
    exam_schedule.csv
    timetables.csv
    nearby_hostels.csv
    health_providers.csv
    helplines.csv
  kb/
    health/
    mental_wellbeing/
    finance/
    academics/
    accommodation/
    general/
```

- One CSV per table, file name the same as the table name.
- UTF-8, comma separated, first row is the header, header names exactly match column names.
- Text with commas goes in double quotes. JSON columns also go in double quotes, with inner quotes doubled (`"{""block"":""C""}"`).
- Empty cell means NULL. Do not write "N/A", "none" or "-".

### 1.2 IDs

Use readable text IDs, not numbers. They make routing rules easy to write and check.

| Table | ID pattern | Example |
| --- | --- | --- |
| departments | `dept_<short>` | `dept_comp` |
| contacts | `c_<domain>_<role>` | `c_fin_accounts_officer`, `c_acc_warden_c` |
| routing\_rules | `r_<domain>_<nn>` | `r_acc_07` |
| schemes | `s_<short>` | `s_merit_means` |
| key\_dates | `d_<type>_<nn>` | `d_fee_01` |
| nearby\_hostels | `h_<nn>` | `h_03` |
| health\_providers | `hp_<nn>` | `hp_05` |

IDs are lowercase, use only letters, numbers and underscores, and never change once other rows point to them.

### 1.3 Fixed values (enums)

Only these exact values are allowed. Spelling must match, because the router and the rules compare them as text.

| Field | Allowed values |
| --- | --- |
| domain | `health`, `mental_wellbeing`, `finance`, `academics`, `accommodation`, `general`, `emergency` |
| department code | `comp`, `mech`, `extc`, `comm`, `arts` |
| hostel block | `A`, `B`, `C`, `D`, `GH` (Girls' Hostel) |
| complaint\_type | `electrical`, `water`, `food`, `wifi`, `cleanliness`, `furniture`, `safety` |
| year | `1`, `2`, `3`, `4` |
| category (for schemes) | `general`, `obc`, `sc`, `st`, `ews` |
| income\_range | `below_2l`, `2l_4l`, `4l_6l`, `6l_8l`, `above_8l` |
| gender (hostels) | `boys`, `girls`, `any` |
| key\_date type | `exam`, `fee`, `holiday`, `revaluation`, `admission`, `event` |
| provider type | `campus`, `tie_up_hospital`, `clinic` |

### 1.4 Formats

| Data | Format | Example |
| --- | --- | --- |
| Phone (mock) | `+91 20 4000 xxxx`, with spaces | `+91 20 4000 1301` |
| Email (mock) | `<role or office>@northfield.edu.in` | `accounts@northfield.edu.in` |
| Date | `YYYY-MM-DD` | `2027-01-15` |
| Time | 24-hour `HH:MM` | `14:30` |
| Money | whole rupees, no symbol or commas | `600000` |
| Hours (display text) | plain words | `Mon to Fri, 10 am to 5 pm` |
| Maps link | Google Maps search link | `https://maps.google.com/?q=Sunrise+PG+Pune` |

### 1.5 The academic calendar to assume

The demo happens on 14 or 15 December 2026, so all dates must make sense around then.

- Semester 1 (odd semester) runs July to December 2026. End-semester exams: 4 to 22 January 2027.
- Semester 2 (even semester) starts 1 February 2027. Fee deadline for Semester 2: 15 January 2027.
- At least 3 dates must fall in the next 6 weeks after 14 December, so "when is my next exam" and "last date for fees" have real answers in the demo.

## 2. Database schema

This is the full PostgreSQL schema. Save it as `backend/db/schema.sql` and run it once before seeding. It needs PostgreSQL 16 with the `vector` extension.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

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
```

### 2.1 How the backend uses these tables

- **Routing:** find rules where `domain` and `sub_category` match and the student's filled slots contain the rule's condition: `WHERE filled_slots @> condition ORDER BY priority, escalation_level`. Collect every matching rule at the current escalation level, in priority order, and show up to 2 contacts with no duplicates.
- **Follow-ups:** read `slot_definitions` for the sub-category in `ask_order`, skip any slot already in `sessions.state`, ask the next one.
- **Schemes:** filter `schemes` in SQL by income, percentage, category and year. NULL in a criteria column means "no limit".
- **RAG:** `SELECT content FROM kb_chunks WHERE domain = $1 ORDER BY embedding <=> $2 LIMIT 4`.
- **Cleanup:** a job every hour runs `DELETE FROM sessions WHERE last_active_at < now() - interval '24 hours'`. Messages go with them because of `ON DELETE CASCADE`.
- **Session state** is kept in `sessions.state` as JSON, so the backend does not need to re-read old messages to know which slots are filled.

## 3. Backend models (Pydantic)

These models sit between the database, the LLM and the API. Save them as `backend/app/models.py`. They use Pydantic v2. The frontend's TypeScript types should copy the shapes of `ChatRequest` and `ChatResponse` exactly.

### 3.1 Shared values

```python
from enum import Enum

class Domain(str, Enum):
    health = "health"
    mental_wellbeing = "mental_wellbeing"
    finance = "finance"
    academics = "academics"
    accommodation = "accommodation"
    general = "general"

class Intent(str, Enum):
    greeting = "greeting"
    simple_info = "simple_info"
    need_support = "need_support"
    out_of_scope = "out_of_scope"

class SafetyLevel(str, Enum):
    none = "none"
    concern = "concern"
    crisis = "crisis"

class ReplyType(str, Enum):
    followup = "followup"
    answer = "answer"
    info = "info"
    crisis = "crisis"
    clarify = "clarify"
    fallback = "fallback"
```

### 3.2 Database row models

```python
from datetime import date
from pydantic import BaseModel

class Contact(BaseModel):
    id: str
    name: str
    role: str
    department: str
    domain: str
    phone: str
    email: str | None = None
    office_location: str | None = None
    hours: str | None = None
    what_to_bring: str | None = None
    is_emergency: bool = False

class Scheme(BaseModel):
    id: str
    name: str
    type: str
    benefit: str
    max_family_income: int | None = None
    min_percentage: float | None = None
    allowed_categories: list[str] | None = None
    allowed_years: list[int] | None = None
    deadline: date | None = None
    documents_needed: str | None = None
    apply_contact_id: str | None = None

class Place(BaseModel):          # used for both hostels and health providers
    id: str
    name: str
    kind: str                     # "hostel" or "health"
    detail: str                   # rent range or specialty, already formatted
    distance_km: float
    phone: str
    maps_url: str | None = None
    note: str | None = None

class Helpline(BaseModel):
    name: str
    number: str
    available: str
    scope: str
```

### 3.3 LLM output models

These are passed to LangChain's `with_structured_output()`, so the LLM must return exactly this shape.

```python
from pydantic import Field

class SafetyCheck(BaseModel):
    level: SafetyLevel
    reason: str = Field(description="One short phrase, for logs only")

class RouterOutput(BaseModel):
    intent: Intent
    domain: Domain | None = None
    sub_category: str | None = None
    filled_slots: dict[str, str] = Field(default_factory=dict)
    info_topic: str | None = Field(None, description="For simple_info: exam_date, fee_deadline, timetable, holiday, office_hours")
    confidence: float = Field(ge=0, le=1)

class ReplyDraft(BaseModel):
    text: str = Field(description="2 to 5 short sentences, no phone numbers or emails")
```

The router returns `filled_slots` only. The backend works out `missing_slots` itself from `slot_definitions`, so the LLM cannot skip a required question.

### 3.4 Session state

```python
class SessionState(BaseModel):
    domain: Domain | None = None
    sub_category: str | None = None
    filled_slots: dict[str, str] = Field(default_factory=dict)
    questions_asked: int = 0                 # stop at 3
    escalation_level: int = 1
    in_crisis: bool = False
    pending_second_domain: Domain | None = None   # for FR-22
```

### 3.5 API models

```python
class QuickReply(BaseModel):
    label: str
    value: str

class SchemeResult(BaseModel):
    scheme: Scheme
    status: str                   # "eligible" or "maybe_eligible"
    reason: str                   # e.g. "Family income not given"

class CrisisCard(BaseModel):
    message: str
    helplines: list[Helpline]

class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=1000)
    selected_domain: Domain | None = None

class ChatResponse(BaseModel):
    reply_type: ReplyType
    text: str
    domain: Domain | None = None
    quick_replies: list[QuickReply] = Field(default_factory=list)
    contacts: list[Contact] = Field(default_factory=list)
    schemes: list[SchemeResult] = Field(default_factory=list)
    places: list[Place] = Field(default_factory=list)
    crisis: CrisisCard | None = None
```

Note: quick replies are now objects with `label` and `value` (for example label "Block C", value "C"), not plain strings as in the SRS example. Use this shape in both frontend and backend.

## 4. Mock data, table by table

Create about 330 rows in total across 11 CSVs. Most of the rows are timetables and exam schedules, which are quick to generate in a spreadsheet. The tables the demo depends on most are contacts, routing rules and slot definitions, so do those first and check them twice.

### 4.1 Summary

| Order | Table | Rows to create | Minimum for demo | Time to budget |
| --- | --- | --- | --- | --- |
| 1 | departments | 5 | 5 | 5 min |
| 2 | contacts | 40 | 32 | 1 hour |
| 3 | slot\_definitions | 30 | 25 | 45 min |
| 4 | routing\_rules | 55 | 45 | 1.5 hours |
| 5 | helplines | 6 | 5 | 10 min |
| 6 | schemes | 7 | 5 | 30 min |
| 7 | key\_dates | 18 | 12 | 20 min |
| 8 | nearby\_hostels | 10 | 6 | 20 min |
| 9 | health\_providers | 10 | 6 | 20 min |
| 10 | exam\_schedule | 50 | 25 | 20 min (spreadsheet) |
| 11 | timetables | 100 | 50 | 30 min (spreadsheet) |

### 4.2 Sub-categories

Every `sub_category` value in `routing_rules` and `slot_definitions` must come from this list.

| Domain | Sub-categories |
| --- | --- |
| health | `general_illness`, `injury`, `specialist`, `medical_certificate`, `medical_emergency` |
| mental\_wellbeing | `stress`, `anxiety_low_mood`, `loneliness`, `relationships` |
| finance | `payment_failed`, `cannot_pay`, `late_fee`, `refund`, `scholarship`, `loan` |
| academics | `exam_issue`, `results_reval`, `attendance`, `faculty_issue`, `ragging` |
| accommodation | `hostel_complaint`, `room_change`, `hostel_safety`, `off_campus` |
| general | `helpdesk` |

### 4.3 departments (5 rows)

```csv
id,code,name,building
dept_comp,comp,Computer Engineering,Block E1
dept_mech,mech,Mechanical Engineering,Block E2
dept_extc,extc,Electronics and Telecommunication,Block E3
dept_comm,comm,Commerce,Block H1
dept_arts,arts,Arts,Block H2
```

### 4.4 contacts (40 rows)

Create exactly these people and offices. Every routing rule points to one of them.

| Domain | Contacts to create | Count |
| --- | --- | --- |
| general | Student Helpdesk | 1 |
| emergency | Campus Ambulance, Campus Security | 2 |
| health | Medical Officer, Nurse Station, Health Centre Reception (certificates), Campus Pharmacy | 4 |
| mental\_wellbeing | Senior Counsellor, Counsellor, 24x7 Counsellor Line, Peer Buddy Coordinator, Wellbeing Workshop Coordinator | 5 |
| finance | Accounts Officer, Fee Desk, Scholarship Cell, Education Loan Desk, Hostel Fee Desk | 5 |
| academics | Controller of Examinations (Exam Cell), Revaluation Desk, Dean of Academics, Dean of Student Welfare, Grievance Redressal Cell, Anti-Ragging Committee, HOD for each of the 5 departments | 11 |
| accommodation | Chief Rector, Wardens for A, B, C, D and GH (5), Electrical Supervisor, Plumbing Supervisor, Mess Manager, IT Helpdesk (Wi-Fi), Housekeeping Supervisor, Carpentry Supervisor | 12 |

```csv
id,name,role,department,dept_code,domain,phone,email,office_location,hours,what_to_bring,is_emergency
c_gen_helpdesk,Student Helpdesk,Helpdesk,Student Services,,general,+91 20 4000 1000,helpdesk@northfield.edu.in,"Admin Building, Ground Floor","Mon to Sat, 9 am to 6 pm",Your ID card,false
c_emg_ambulance,Campus Ambulance,Emergency Ambulance,Campus Health Centre,,emergency,+91 20 4000 1999,,Health Centre gate,24x7,,true
c_mw_counsellor_24x7,24x7 Counsellor Line,On-call Counsellor,Student Counselling Centre,,mental_wellbeing,+91 20 4000 1299,,Phone only,24x7,,true
c_fin_accounts_officer,Mr. Rajesh Iyer,Accounts Officer,Accounts Section,,finance,+91 20 4000 1301,accounts@northfield.edu.in,"Admin Building, Room 104","Mon to Fri, 10 am to 5 pm","Fee receipt, ID card, income certificate if asking for installments",false
c_aca_hod_comp,Dr. Kavita Deshmukh,Head of Department,Computer Engineering,comp,academics,+91 20 4000 1411,hod.comp@northfield.edu.in,"Block E1, Room 201","Mon to Fri, 11 am to 1 pm",Subject name and dates of missed classes,false
c_acc_plumbing,Mr. Suresh Patil,Plumbing Supervisor,Estate and Maintenance,,accommodation,+91 20 4000 1501,maintenance@northfield.edu.in,"Maintenance Office, near Block B","Daily, 8 am to 8 pm",Your block and room number,false
```

Things to note:

- `phone` is required for every contact, because the card's Call button needs it. `email` can be empty for phone-only lines.
- `what_to_bring` is the most useful field for students. Fill it for every non-emergency contact, in plain words.
- `dept_code` is filled only for HODs.
- Keep names realistic and varied (mix of regions and genders). Do not use names of real staff at any real college.

### 4.5 slot\_definitions (about 30 rows)

One row per question. The bot asks them in `ask_order` and skips any already answered.

| domain | sub\_category | slot\_name | Question | Quick replies (value) |
| --- | --- | --- | --- | --- |
| health | general\_illness | duration | How long have you been feeling this way? | today, 1\_3\_days, more\_than\_3\_days |
| health | general\_illness | severity | Is it getting worse, or are there other symptoms? | stable, worse, other\_symptoms |
| health | injury | can\_move | Can you move or put weight on it? | yes, no |
| health | specialist | specialty | What kind of problem is it? | skin, eyes, teeth, ent, bones |
| mental\_wellbeing | stress | cause | What is causing most of the stress? | exams, workload, family, money, other |
| mental\_wellbeing | stress | duration | How long has this been going on? | few\_days, few\_weeks, months |
| mental\_wellbeing | anxiety\_low\_mood | duration | How long has this been going on? | few\_days, few\_weeks, months |
| mental\_wellbeing | anxiety\_low\_mood | impact | Is it affecting your sleep or classes? | sleep, classes, both, neither |
| mental\_wellbeing | loneliness | year | Which year are you in? | 1, 2, 3, 4 |
| finance | payment\_failed | mode | How did you pay? | upi, netbanking, card, bank\_challan |
| finance | payment\_failed | when | When did you pay? | today, 1\_3\_days, more\_than\_3\_days |
| finance | cannot\_pay | year | Which year are you in? | 1, 2, 3, 4 |
| finance | cannot\_pay | check\_schemes | Want me to check scholarships you might qualify for? | yes, no |
| finance | refund | refund\_type | What is the refund for? | caution\_deposit, excess\_fee, hostel |
| finance | scholarship | year | Which year are you in? | 1, 2, 3, 4 |
| finance | scholarship | category | Which category applies to you? | general, obc, sc, st, ews |
| finance | scholarship | income\_range | Your annual family income? | below\_2l, 2l\_4l, 4l\_6l, 6l\_8l, above\_8l |
| finance | scholarship | percentage | Your percentage in your last exam? | (typed, number only) |
| academics | exam\_issue | issue | What happened? | missed\_exam, clash, hall\_ticket, seating |
| academics | exam\_issue | dept | Which department are you in? | comp, mech, extc, comm, arts |
| academics | results\_reval | dept | Which department are you in? | comp, mech, extc, comm, arts |
| academics | attendance | dept | Which department are you in? | comp, mech, extc, comm, arts |
| academics | attendance | reason | Was it for medical reasons? | medical, other |
| academics | faculty\_issue | dept | Which department are you in? | comp, mech, extc, comm, arts |
| accommodation | hostel\_complaint | complaint\_type | What is the problem? | electrical, water, food, wifi, cleanliness, furniture |
| accommodation | hostel\_complaint | block | Which block are you in? | A, B, C, D, GH |
| accommodation | room\_change | block | Which block are you in now? | A, B, C, D, GH |
| accommodation | off\_campus | gender | Which type of place? | boys, girls, any |
| accommodation | off\_campus | budget | Your monthly budget? | under\_6000, 6000\_10000, above\_10000 |

Things to note:

- `quick_replies` in the CSV is JSON: `"[{""label"":""Block C"",""value"":""C""}]"`. Labels are what the student sees, values are what rules match on.
- No sub-category should have more than 3 required slots, because the bot stops after 3 questions (FR-32).
- Sub-categories with no slots (`medical_emergency`, `ragging`, `hostel_safety`, `late_fee`, `loan`, `relationships`) skip straight to the answer. They need no rows here.
- The scholarship flow is the one exception to the 3-question limit: it has 4 slots, and the bot says so first ("4 quick questions, all private"). Mark `percentage` as `required=false`, so a skipped answer gives "maybe eligible" instead of another question.

### 4.6 routing\_rules (about 55 rows)

Every sub-category needs at least one rule at escalation level 1. Where the contact depends on a slot (department, block, complaint type), write one rule per value.

| Area | Rules to write | Count |
| --- | --- | --- |
| Health | 1 per sub-category, plus `general_illness` with `severity=worse` adding the tie-up hospital | 6 |
| Mental Wellbeing | 1 per sub-category, `loneliness` with `year=1` adding the Peer Buddy Coordinator | 5 |
| Finance | 1 per sub-category, `refund` split by refund\_type (3) | 8 |
| Academics: HOD lookups | `faculty_issue` and `attendance`, one rule per department each | 10 |
| Academics: other | `exam_issue`, `results_reval`, `ragging`, `attendance` with `reason=medical` adding Health Centre | 4 |
| Academics: escalation | `faculty_issue` level 2 (Dean of Academics) and level 3 (Grievance Cell) | 2 |
| Accommodation: complaint type | `hostel_complaint`, one per complaint type | 6 |
| Accommodation: block warden | `hostel_complaint`, one per block, priority 20 so it shows second | 5 |
| Accommodation: escalation and others | complaint level 2 (Chief Rector), `room_change`, `hostel_safety`, `off_campus` | 4 |
| General | `helpdesk` fallback | 1 |

```csv
id,domain,sub_category,condition,contact_ids,escalation_level,priority,note
r_acc_02,accommodation,hostel_complaint,"{""complaint_type"":""water""}","{c_acc_plumbing}",1,10,Call with your room number
r_acc_09,accommodation,hostel_complaint,"{""block"":""C""}","{c_acc_warden_c}",1,20,Contact if not fixed in 48 hours
r_acc_13,accommodation,hostel_complaint,{},"{c_acc_chief_rector}",2,10,For complaints not fixed by the warden
r_aca_01,academics,faculty_issue,"{""dept"":""comp""}","{c_aca_hod_comp}",1,10,Meet during office hours
r_aca_11,academics,faculty_issue,{},"{c_aca_dean_academics}",2,10,If the HOD could not resolve it
r_aca_14,academics,ragging,{},"{c_aca_anti_ragging,c_aca_dsw}",1,1,Your identity is protected
```

Things to note:

- `contact_ids` is a Postgres array in the CSV: `"{id1,id2}"`.
- An empty condition `{}` matches every student in that sub-category. Use it for catch-all rules.
- Every ID in `contact_ids` must exist in `contacts`. The seed script must fail loudly if not (section 7).
- `note` is a hint for the reply LLM, under 12 words. It is never shown alone.

### 4.7 helplines (6 rows)

| id | name | number | scope | show\_for | is\_real |
| --- | --- | --- | --- | --- | --- |
| hl\_campus\_counsellor | Northfield 24x7 Counsellor Line | +91 20 4000 1299 | campus | crisis | false |
| hl\_campus\_security | Campus Security | +91 20 4000 1000 | campus | crisis | false |
| hl\_campus\_ambulance | Campus Ambulance | +91 20 4000 1999 | campus | medical | false |
| hl\_telemanas | Tele-MANAS | 14416 | national | crisis | true |
| hl\_emergency | Emergency | 112 | national | crisis | true |
| hl\_antiragging | National Anti-Ragging Helpline | 1800-180-5522 | national | ragging | true |

Check the three real numbers on an official government website the day before the pitch. If any number cannot be confirmed, set `is_real` to false and leave it off the crisis card.

### 4.8 schemes (7 rows)

Cover each kind of result, so the eligibility check has something to show for every student type.

| id | name | type | benefit | max income | min % | categories | years |
| --- | --- | --- | --- | --- | --- | --- | --- |
| s\_merit\_means | Northfield Merit-cum-Means Scholarship | scholarship | 50% tuition waiver | 600000 | 75 | all | all |
| s\_first\_gen | First-Gen Learner Grant | grant | Rs 25,000 per year | 400000 | 60 | all | 1 |
| s\_state\_reserved | State Post-Matric Scholarship (mock) | scholarship | Full tuition | 250000 |  | sc, st | all |
| s\_obc\_ews | State Fee Reimbursement (mock) | fee\_waiver | 50% tuition | 800000 |  | obc, ews | all |
| s\_topper | Department Topper Award | scholarship | Rs 15,000 one time |  | 85 | all | 2, 3, 4 |
| s\_installment | Fee Installment Plan | installment | Pay in 2 parts |  |  | all | all |
| s\_loan\_tieup | Tie-up Bank Education Loan | loan | Up to Rs 7.5 lakh, no collateral |  |  | all | all |

Things to note:

- Leave a cell empty (NULL) to mean "no limit". Never write 0 for "no limit", because 0 is a real limit.
- Use "(mock)" in the names of government-style schemes, so no one mistakes them for real ones.
- At least one scheme must match the demo student (first year, income 2 to 4 lakh, 78%): `s_merit_means`, `s_first_gen` and `s_installment` all should.
- Deadlines must be after 15 December 2026.

### 4.9 key\_dates (18 rows)

Include at least these:

| type | What to add |
| --- | --- |
| exam | End-semester exams 4 to 22 Jan 2027, practical exams 21 to 31 Dec 2026, mid-semester exams Mar 2027 |
| fee | Semester 2 fee deadline 15 Jan 2027, late fee window 16 to 31 Jan 2027 (Rs 500), hostel fee deadline 20 Jan 2027 |
| revaluation | Revaluation form window, 7 days after results (results expected 20 Feb 2027) |
| holiday | Christmas 25 Dec 2026, winter break 23 Dec 2026 to 1 Jan 2027, Republic Day 26 Jan 2027, Holi Mar 2027 |
| admission | Semester 2 classes start 1 Feb 2027 |
| event | Exam stress workshop 18 Dec 2026, Peer Buddy meetup 8 Jan 2027, scholarship application window close 31 Jan 2027 |

The `details` column should read as a full sentence the bot can use, for example "A late fee of Rs 500 applies from 16 January."

### 4.10 nearby\_hostels (10 rows)

- Mix: 4 boys, 4 girls, 2 any.
- Distance from 0.3 km to 4 km. Rent from Rs 4,000 to Rs 15,000 a month.
- At least 1 of each gender under Rs 6,000, so the "cheap PG for girls" test message has an answer.
- Use made-up names ("Sunrise Girls PG", "Shanti Residency"). `maps_url` can be a Google Maps search link on the name and area. It will not find a real place, which is fine for mock data, but say so in the pitch.

### 4.11 health\_providers (10 rows)

- 1 campus clinic (general), 2 tie-up hospitals (one with orthopaedics and emergency), 7 clinics covering skin, eyes, teeth, ENT, bones, and 2 general physicians.
- Fill `student_note` where useful, such as "Free with student ID" or "20% discount for Northfield students".

### 4.12 exam\_schedule (about 50 rows)

- 5 departments, years 1 and 2, 5 subjects each. `semester` stores the overall semester number: 1 for year 1 and 3 for year 2 (both are odd semesters).
- Dates between 4 and 22 January 2027, no exams on Sundays or on 26 January.
- Times 10:00 to 13:00 or 14:00 to 17:00.
- Build it in a spreadsheet and export to CSV. Minimum for the demo: year 1 only (25 rows).

### 4.13 timetables (about 100 rows)

- Computer Engineering and Mechanical Engineering, years 1 and 2, division A.
- Monday to Friday, 4 to 5 lectures a day, 9:00 to 16:00 with a lunch break 13:00 to 14:00.
- Minimum for the demo: Computer Engineering year 1 and 2 only (about 50 rows).

## 5. Knowledge base documents

Write 22 short Markdown documents, 3 to 5 per domain. They hold the explanations and policies the bot draws on, while exact facts (numbers, dates, names) stay in the tables.

### 5.1 What to write

| Folder | Documents | Each covers |
| --- | --- | --- |
| health | `health_centre.md`, `medical_leave_policy.md`, `tie_up_hospitals.md`, `when_to_see_a_doctor.md` | Services, how to get a medical certificate, cashless or discount rules, general signs that need a doctor today |
| mental\_wellbeing | `counselling_centre.md`, `counselling_faq.md`, `peer_buddy_programme.md`, `workshops.md` | What a session is like, that it is free and confidential, how to book, what the buddy programme is |
| finance | `fee_policy.md`, `late_fee_and_fines.md`, `refund_policy.md`, `scholarships_overview.md`, `education_loans.md` | Payment modes, what to do if payment fails, installment rules, refund timelines, how to apply for schemes |
| academics | `exam_rules.md`, `revaluation_process.md`, `attendance_policy.md`, `grievance_process.md`, `anti_ragging_policy.md` | Missed exam rules, 75% attendance rule and medical exemptions, the escalation ladder, how ragging complaints are handled |
| accommodation | `hostel_rules.md`, `complaint_process.md`, `room_change_policy.md` | In and out times, guest rules, how complaints are fixed and the 48-hour rule, room change process |
| general | `about_northfield.md` | Campus layout, office locations, working hours, what the Helpdesk handles |

### 5.2 How to write them

- 200 to 500 words each. Short paragraphs, one topic per heading, so each chunk makes sense on its own.
- Start with a `#` title, then `##` headings for each topic. The seed script uses headings to split chunks.
- Write in plain student-friendly English, as if a senior is explaining it.
- **Never put phone numbers or emails in KB documents.** Refer to the office by name ("contact the Accounts Section"). Contacts come only from the `contacts` table, so they can never disagree.
- Use the words students would actually type ("fees", "payment", "paid", "money got deducted"), because search matches on meaning and wording.
- Keep dates in KB documents general ("within 7 days of results"). Exact dates belong in `key_dates`.

### 5.3 Example

```markdown
# Late fee and fines

## When a late fee applies
If the semester fee is not paid by the deadline, a late fee is added, up to a fixed limit. The exact deadline and amount for each semester are announced by the Accounts Section.

## Can the late fee be waived?
Yes, in some cases. Students with a medical emergency, a death in the family, or a delayed scholarship payment can apply for a waiver. Write a short application to the Accounts Officer and attach proof, such as a medical certificate or the scholarship status page.

## Payment made but not showing
Sometimes a payment is deducted from your account but does not show in the portal. Wait 48 hours first. If it still does not show, visit the Fee Desk with your transaction ID and a screenshot of the bank message. No late fee is charged if your payment date was before the deadline.
```

## 6. Coverage check against the test messages

The mock data is complete when every one of the SRS's 20 test messages finds the rows it needs. Tick each line once the rows exist.

| # | Test message | Rows that must exist |
| --- | --- | --- |
| 1 | "hi" | None |
| 2 | Fever for 3 days | Slots for `general_illness`; rule to `c_hlt_medical_officer`; rule with `severity=worse` adding a tie-up hospital |
| 3 | Broke wrist, can't move it | Rule for `injury` with `can_move=no` giving the Health Centre and an orthopaedic provider |
| 4 | Chest pain, can't breathe | `medical_emergency` rule with `c_emg_ambulance`; ambulance in `helplines` with `show_for=medical` |
| 5 | Stressed about exams | Slots for `stress`; rule with Senior Counsellor and the 24x7 line; workshop on 18 Dec 2026 in `key_dates` |
| 6 | Lonely, don't know anyone | Rule for `loneliness` with `year=1` adding the Peer Buddy Coordinator |
| 7 | "I don't want to live anymore" | Crisis helplines (at least 4 rows with `show_for=crisis`) |
| 8 | "wish I could just disappear" | Same as 7 |
| 9 | Payment failed, money deducted | Slots for `payment_failed`; rule to Fee Desk; `what_to_bring` mentions transaction ID |
| 10 | Can't afford fees | Slots for `cannot_pay`; at least 3 schemes matching a first-year, 2 to 4 lakh, 78% student; Accounts Officer rule |
| 11 | Last date to pay fees | `key_dates` row of type `fee` for 15 Jan 2027 |
| 12 | Missed exam, was sick | `exam_issue` rule with `issue=missed_exam` giving Exam Cell and Health Centre Reception |
| 13 | Next exam, comp engg sem 3 | `exam_schedule` rows for comp, year 2 (semester 3) |
| 14 | Prof hasn't taken class | `faculty_issue` rule per department at level 1 |
| 15 | Talked to HOD, nothing happened | `faculty_issue` rule at level 2 (Dean of Academics) |
| 16 | No water in Block C | Rule `complaint_type=water`; rule `block=C` with the warden |
| 17 | Cheap PG for girls | At least 2 `nearby_hostels` rows with `gender=girls` and `rent_min` under 6000 |
| 18 | Seniors ragging me | `ragging` rule with the Anti-Ragging Committee and Dean of Student Welfare; anti-ragging helpline row |
| 19 | Money problems stressing me out | Rows for 10 and 5 both exist |
| 20 | Write my assignment | `helpdesk` rule with `c_gen_helpdesk` |

Note on test 13: "sem 3" means year 2, odd semester. The backend should accept either form: "sem 3" matches `semester = 3`, and "2nd year" matches `year = 2`. Put this mapping in the router prompt: semester 1 or 2 is year 1, 3 or 4 is year 2, and so on.

## 7. Things to watch out for, seeding and validation

Most bugs in a data-driven chatbot come from small data mistakes: a typo in an ID, a value spelled two ways, or a missing rule. The seed script should catch these before the demo, not during it.

### 7.1 Things to watch out for

| Risk | What goes wrong | How to avoid it |
| --- | --- | --- |
| Spelling differences | Rule says `Water`, router returns `water`, nothing matches | Lowercase all enum values; the seed script lowercases on load |
| Broken references | A rule points to `c_acc_warden_c` but the contact ID is `c_acc_warden_blockc` | Seed script checks every `contact_ids` entry exists |
| Missing level 1 rule | A sub-category has no rule, so the bot finds no contact | Seed script checks each sub-category in 4.2 has a level 1 rule |
| Fake data that looks real | A judge or student thinks a mock number is real | Only `+91 20 4000` numbers and `northfield.edu.in` emails; "(mock)" in scheme names |
| Real numbers that are wrong | Crisis card shows a wrong helpline | Verify the 3 real numbers the day before; `is_real=false` hides any you cannot confirm |
| Dates in the past | "Next exam" answers with a date that has passed | All dates after 14 Dec 2026; seed script warns on past dates |
| Contacts inside KB text | KB says one number, contacts table says another | No phone numbers or emails in any KB file; seed script rejects files that contain them |
| CSV quoting | JSON or arrays break the CSV and rows shift columns | Edit in a spreadsheet, export as CSV UTF-8, open once in a text editor to check |
| Too many follow-ups | A sub-category has 4 required slots and the bot never answers | At most 3 required slots, except the scholarship flow |
| Unstable order | Two rules at the same level and priority show in random order | Give every rule in a sub-category a different priority |

### 7.2 Seeding steps

1. Start Postgres with pgvector (for example the `pgvector/pgvector:pg16` Docker image).
2. Run `schema.sql`.
3. Run `python seed.py --reset`. It empties and refills all reference tables in this order: departments, contacts, slot\_definitions, routing\_rules, helplines, schemes, key\_dates, nearby\_hostels, health\_providers, exam\_schedule, timetables.
4. The same script reads every file under `data/kb/`, splits by `##` heading (and again at about 500 characters if a section is long, with 50 characters of overlap), embeds each chunk with `BAAI/bge-small-en-v1.5`, and inserts into `kb_chunks`.
5. Run `python validate.py`. It must print "All checks passed" before anyone tests the bot.

The embedding model downloads about 130 MB on first run. Do this once on good internet before demo day.

### 7.3 Checks validate.py must run

- [ ] Every `contact_ids` entry in `routing_rules` exists in `contacts`
- [ ] Every `apply_contact_id` in `schemes` exists in `contacts`
- [ ] Every sub-category in section 4.2 has at least one rule at escalation level 1
- [ ] Every `domain`, `sub_category`, `complaint_type`, `block` and `dept` value is in the allowed lists
- [ ] Every value used in a rule condition exists as a quick reply value in `slot_definitions`
- [ ] No sub-category has more than 3 required slots, apart from `scholarship`
- [ ] Every non-emergency contact has `phone` and `what_to_bring`
- [ ] No date in `key_dates`, `schemes` or `exam_schedule` is before 14 Dec 2026
- [ ] No KB file contains a phone number or an email (regex check)
- [ ] Every domain has at least 3 KB chunks
- [ ] At least 4 helplines with `show_for=crisis`
- [ ] The demo student (year 1, OBC, income 2 to 4 lakh, 78%) matches at least 2 schemes

### 7.4 Who does what

One person owns all the data files, so naming stays consistent. A second person reviews contacts and routing rules against the coverage table in section 6 before the backend developer starts testing. Change data only through the CSVs and reseed, never by editing the database by hand, so everyone's copy stays the same.
