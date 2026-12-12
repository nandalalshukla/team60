# Student Self-Support Portal: Software Requirements Specification

Dec 11, 2026 · @Harjap

## 1. Introduction

This SRS describes a chatbot that helps university students find the right support person fast. The student types their problem, the bot asks a few follow-up questions, and then it gives the correct contact (phone and email) with the details they need. Simple questions like exam dates get a direct answer.

The project is built for ServiceNow's Virtual Co-Innovation Day, Track 04 (Self-Service Support Portal). Pitches happen on 14 or 15 December 2026.

### 1.1 Purpose of this document

This document tells the team exactly what to build, how each part behaves, and how we will know it works. Anyone on the team should be able to pick a section and build from it without asking.

### 1.2 Scope

The system will:

- Let a student chat anonymously through a WhatsApp-style web page.
- Understand which area the problem belongs to: Health, Mental Wellbeing, Finance, Academics or Accommodation.
- Ask 1 to 3 follow-up questions to narrow the problem down.
- Give the right contact card (name, role, phone, email, office, hours, what to bring).
- Answer simple factual questions directly (exam dates, fee deadlines, timetable).
- Detect crisis messages and show emergency help immediately.

The system will not book appointments, send emails, raise tickets or take any action on the student's behalf. It informs and routes only.

### 1.3 Who should read this

| Reader | What they need from it |
| --- | --- |
| Backend developer | Architecture, pipeline, API, database (sections 4, 5, 7, 8) |
| Frontend developer | UI screens and API contract (sections 8, 9) |
| Data and content owner | Knowledge base and mock data (section 7) |
| Pitch owner | Problem, workflows, demo plan (sections 2, 6, 13) |
| Judge (optional) | Sections 1, 2 and 6 give the full picture |

### 1.4 Terms used

| Term | Meaning |
| --- | --- |
| Domain | One support area: Health, Mental Wellbeing, Finance, Academics, Accommodation |
| Router | The step that decides which domain a message belongs to |
| Slot | One piece of information the bot needs before it can route, like "hostel block" or "type of fee issue" |
| Follow-up | A question the bot asks to fill a slot |
| Contact card | The structured box showing a support person's details |
| Knowledge base (KB) | The documents and tables each domain reads from |
| RAG | Retrieval Augmented Generation: the bot looks up facts from the KB before answering, instead of making them up |
| Crisis path | The special flow for messages that suggest self-harm or severe distress |
| Session | One anonymous conversation, identified by a random ID |

### 1.5 Assumptions

- All university data is mock. We use a fictional institution called **Northfield University** with Indian-style roles (HOD, Dean, Rector, Warden, Exam Cell).
- The bot works in English only.
- Students are anonymous. There is no login.
- The demo runs on a laptop browser and should also work on a phone browser.
- The AI model is called through a free API (Groq by default). Free tiers have rate limits, so the demo needs a backup plan (section 10).

## 2. Problem statement

Students at Northfield University do not know which of 12 departments to contact when they are struggling, so they give up or wait too long, and small problems turn into crises.

### 2.1 The situation

- Mental health referrals have gone up by 40%.
- Support is spread across 12 departments that do not share information.
- The typical wait for a first appointment is 3 weeks.

### 2.2 Our user

**Aarav, a first-year student living in the campus hostel.** He is away from home for the first time. He does not know the campus well, he does not know who the HOD or the Rector is, and he is too shy to walk into an office and ask.

Right now, when something goes wrong, this is what happens:

1. His fee payment fails and he is worried about a late fine. He asks friends, who give different answers.
2. He emails the general office. The reply takes four days and points him to a different office.
3. Meanwhile, stress builds. He stops sleeping well and misses two lectures.
4. By the time he reaches the right person, he has a fine, missed classes and is close to burning out.

### 2.3 What is going wrong

The help exists. The problem is that students cannot find it quickly. Information is scattered across notice boards, PDFs, WhatsApp groups and word of mouth. Nobody gives a student one clear answer: "This is your problem, this is the person, here is how to reach them."

### 2.4 Why it matters

- Every day lost finding the right office is a day the problem gets worse.
- Students who cannot find help often stop trying, which leads to poor grades, dropouts or mental health crises.
- Staff waste time answering questions that belong to another department.

### 2.5 Our answer in one line

One friendly chat window where a student describes their problem in their own words and, within 2 minutes, gets the right person's contact details and exactly what to do next.

## 3. Overall description

The product is a single web app with one chat window. Behind it sits one backend that classifies the problem, asks follow-ups, looks up verified data and replies.

### 3.1 The five support domains

| Domain | What it covers | Example messages |
| --- | --- | --- |
| Health | Physical illness, injuries, campus clinic, nearby hospitals and specialists | "I have had a fever for 3 days", "I twisted my ankle" |
| Mental Wellbeing | Stress, anxiety, low mood, loneliness, sleep problems, homesickness, relationship worries | "I feel overwhelmed all the time", "I can't sleep before exams" |
| Finance | Fee payment, deadlines, fines, refunds, scholarships, government schemes, education loans | "My fee payment failed", "Am I eligible for any scholarship?" |
| Academics | Exams, results, revaluation, attendance, faculty or department issues | "I missed my exam due to illness", "Our professor never takes classes" |
| Accommodation | On-campus hostel complaints (electrical, water, food, Wi-Fi, cleanliness, safety) and nearby off-campus hostels or PGs | "No water in Block C since morning", "Need a PG near campus" |

The crisis path sits above all five. It can interrupt any conversation at any point.

### 3.2 User types

| User | How they use it | Access |
| --- | --- | --- |
| Student | Chats with the bot to find help | Anonymous, no login |
| Team admin (us) | Edits mock data and knowledge base files, reloads them | Direct database or seed scripts, no admin UI in this version |

### 3.3 Operating environment

- **Frontend:** Next.js app, runs in Chrome, Edge, Firefox and Safari, desktop and mobile.
- **Backend:** FastAPI on Python 3.11 or newer.
- **Database:** PostgreSQL 16 with the pgvector extension.
- **AI model:** Groq API (Llama family model). Any OpenAI-compatible free API can replace it with a config change.
- **Hosting for demo:** local laptop, or free tiers (Vercel for frontend, Render or Railway for backend, Neon or Supabase for Postgres).

### 3.4 Constraints

- About 2.5 days of build time (12 to 14 December 2026) with 3 to 4 people.
- Free API tiers only, so there are rate limits.
- No real university data. Everything is mock.
- The bot must never invent a phone number, email or scheme. All contact data comes from the database.
- The bot is not a doctor or counsellor. It must never diagnose or give medical treatment advice.

## 4. System architecture and tech stack

One chatbot with one pipeline, five domain knowledge bases and one database. The "agents" from the concept sketch are domain modules inside the same backend, not five separate systems. This keeps the build small and the demo reliable.

&#91;embedded content: system architecture · 5 pipeline steps\]

A message passes through five steps in order. Step 4 is the one that keeps the bot honest: every contact on screen is read from Postgres, not written by the LLM.

### 4.1 Tech stack

| Layer | Choice | Why |
| --- | --- | --- |
| Frontend | Next.js 14+ (App Router), Tailwind CSS | Fast to build a WhatsApp-style UI, deploys free on Vercel |
| Backend | FastAPI (Python) | Simple, async, good fit with LangChain |
| AI orchestration | LangChain (langchain-groq, langchain-postgres) | Structured output for routing, retrieval helpers |
| LLM | Groq API, a Llama 3.x 70B class model for replies, an 8B class model for quick classification | Free tier, very fast responses |
| Embeddings | sentence-transformers, `BAAI/bge-small-en-v1.5` (384 dimensions), runs locally | Groq does not offer embeddings; this one is free and small |
| Database | PostgreSQL 16 + pgvector | One database for both structured data (contacts, dates, schemes) and vectors |
| Vector store | pgvector (recommended) | ChromaDB also works, but pgvector avoids running a second store |

Use pgvector unless the team hits setup trouble. If that happens, switch the retriever to ChromaDB; nothing else changes.

### 4.2 The pipeline in plain words

Every student message goes through the same five steps, in this order:

1. **Crisis check.** A fast keyword scan, then a small LLM safety check. If it is a crisis, everything else is skipped and the crisis card is shown.
2. **Understand.** The router LLM reads the message and the conversation so far, and returns a small JSON: which domain, which sub-category, whether it is a simple info question, and which slots are still missing.
3. **Ask or answer.** If important slots are missing, the bot asks the next follow-up question with quick-reply buttons. If it is a simple info question, the backend looks up the answer in the database.
4. **Look up.** Once slots are filled, the backend fetches the right contacts from the `contacts` table by rule, and pulls supporting text from that domain's knowledge base using vector search.
5. **Reply.** The reply LLM writes a short, warm message using only the looked-up facts. Contact cards are built by the backend from database rows, never typed by the LLM.

### 4.3 The key safety design

The LLM never writes phone numbers or emails. It only returns **contact IDs**. The backend fetches the real record and the frontend renders it as a card. This makes it impossible for the bot to invent a fake number, which is the biggest risk in a support chatbot.

## 5. Functional requirements

Each requirement has an ID so the team can track it. Priority: **Must** = needed for the demo, **Should** = add if time allows, **Could** = only if everything else is done.

### 5.1 Chat and session

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | When the page opens, the frontend creates an anonymous session (random UUID) and stores it in the browser for that tab. | Must |
| FR-02 | The welcome screen shows a greeting, five domain buttons and a text box saying "What do you need help with?" | Must |
| FR-03 | The student can either tap a domain button or type freely. Tapping a button sets the domain and skips the router. | Must |
| FR-04 | The bot keeps the last 10 messages of the session as context for follow-ups. | Must |
| FR-05 | A "Start over" button clears the session and returns to the welcome screen. | Must |
| FR-06 | Sessions and messages are deleted automatically 24 hours after the last message. | Should |

### 5.2 Crisis detection

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-10 | Every message is checked for crisis signals before any other step. | Must |
| FR-11 | Layer 1 is a keyword and phrase list (for example "kill myself", "end it all", "no reason to live", "hurt myself"). A match triggers the crisis path at once. | Must |
| FR-12 | Layer 2 is a short LLM safety check that returns `none`, `concern` or `crisis`, to catch indirect phrases like "I don't want to wake up tomorrow". | Must |
| FR-13 | On `crisis`, the bot shows a fixed crisis card (text written by us, not generated): campus 24x7 counsellor line, campus security, national helplines and emergency number. | Must |
| FR-14 | On `concern`, the bot replies with care, shows the Mental Wellbeing counselling contact and gently asks if the student is safe right now. | Must |
| FR-15 | After the crisis card, the bot does not continue with normal follow-ups unless the student says they want to. | Must |

### 5.3 Routing and understanding

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-20 | The router returns JSON: `domain`, `sub_category`, `intent` (`simple_info`, `need_support`, `greeting`, `out_of_scope`), `filled_slots`, `missing_slots`, `confidence`. | Must |
| FR-21 | If confidence is below 0.6, the bot asks one clarifying question with the five domains as quick replies. | Must |
| FR-22 | If a message touches two domains (for example money worries causing stress), the bot handles the main one first, then offers the second: "Would you also like help with the stress?" | Should |
| FR-23 | Greetings and thanks get a short friendly reply without routing. | Must |
| FR-24 | Out-of-scope messages (for example "write my assignment") get a polite refusal and the General Student Helpdesk contact. | Must |

### 5.4 Follow-up questions

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-30 | Each sub-category has a fixed list of required slots (section 6). | Must |
| FR-31 | The bot asks only for slots that are still missing. If the first message already says "no water in Block C", it does not ask for the block again. | Must |
| FR-32 | The bot asks at most 3 follow-up questions before giving an answer. | Must |
| FR-33 | Each follow-up comes with quick-reply buttons where the answers are predictable (for example hostel blocks, fee issue types). The student can still type. | Must |
| FR-34 | Every follow-up has a "Skip" option. If skipped, the bot gives the best general contact for that domain. | Should |

### 5.5 Answers and contacts

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-40 | Simple info questions (exam dates, fee deadlines, timetable, holidays, office hours) are answered from database tables, without a contact card. | Must |
| FR-41 | Support answers include 1 or 2 contact cards chosen by routing rules in the database, not by the LLM's guess. | Must |
| FR-42 | A contact card shows: name, role, department, phone, email, office location, working hours, and "what to bring or mention". | Must |
| FR-43 | Phone and email on the card are tap-to-call (`tel:`) and tap-to-email (`mailto:`) links. | Must |
| FR-44 | The reply text is 2 to 5 short sentences: acknowledge the problem, say who to contact and why, give one next step. | Must |
| FR-45 | If the KB has no answer, the bot says "I'm not sure about that" and shows the General Student Helpdesk card. It never guesses. | Must |
| FR-46 | Finance answers that involve schemes show the eligibility result (eligible, maybe eligible, not eligible) with the reason. | Must |
| FR-47 | Off-campus accommodation answers show a list of up to 3 nearby hostels or PGs with distance, rent range and a Google Maps link. | Must |
| FR-48 | After an answer, the bot shows quick replies: "That helped", "I need something else", "Start over". | Should |

## 6. Workflows

Every conversation follows the same main flow. Only the follow-up questions and the contacts change from domain to domain.

### 6.1 Main flow

&#91;embedded content: main conversation flow · 2 decisions, 1 loop\]

The crisis check always runs first. Support needs loop through follow-up questions until the slots are filled or 3 questions have been asked, then the bot replies with verified contact cards. The same steps in words:

1. Student sends a message (typed or a domain button).
2. Crisis check runs. If crisis, show crisis card and stop (6.7).
3. Router decides the intent and domain.
4. Greeting or thanks: short friendly reply, wait for the next message.
5. Simple info question: look up the answer table, reply directly (6.8).
6. Out of scope or unclear: polite reply plus General Helpdesk, or one clarifying question (6.9).
7. Support need: check which slots are missing for that sub-category.
8. Slots missing and fewer than 3 questions asked: ask the next follow-up with quick replies, go back to step 1.
9. Slots filled (or 3 questions reached): fetch contacts by rule, pull KB text, generate reply, show contact cards.
10. Show closing quick replies: "That helped", "I need something else", "Start over".

### 6.2 Health

| Sub-category | Slots to fill | Who the bot gives |
| --- | --- | --- |
| General illness (fever, cold, stomach) | symptoms, how many days, is it severe now | Campus Health Centre doctor. If severe or more than 3 days, also the nearest tie-up hospital. |
| Injury | body part, can you walk or move it | Campus Health Centre. If cannot move it, also orthopaedic at tie-up hospital. |
| Specialist need (skin, eyes, teeth, ENT) | type of problem | Matching specialist from `health_providers` |
| Medical leave or certificate | none | Health Centre for the certificate, plus Exam Cell if it affects an exam |

If the student says the problem is an emergency (chest pain, cannot breathe, heavy bleeding, fainting), the bot skips follow-ups and shows the ambulance and campus emergency numbers first.

**Example**

> **Student:** I've had a fever since Monday\
**Bot:** Sorry you're unwell. Is it getting worse, or do you have any other symptoms like a rash or trouble breathing?\
*\[No, just fever\] \[Getting worse\] \[Other symptoms\]*\
**Student:** Just fever\
**Bot:** Since it's been 3 days, it's worth seeing a doctor today. The Campus Health Centre is open until 8 pm and consultation is free with your ID card.\
*\[Contact card: Dr. Meera Kulkarni, Campus Health Centre\]*

### 6.3 Mental Wellbeing

| Sub-category | Slots to fill | Who the bot gives |
| --- | --- | --- |
| Stress or exam pressure | what is causing it, how long | Student Counselling Centre, plus the stress management workshop if one is listed this month |
| Anxiety or low mood | how long, is it affecting sleep, eating or classes | Student Counselling Centre (book a one-to-one session) |
| Loneliness or homesickness | first year or not | Peer Support Buddy programme and Counselling Centre |
| Relationship or family worries | none required | Counselling Centre |

Rules for this domain:

- Tone is gentle and slow. The first line always acknowledges the feeling before anything else.
- The bot never diagnoses ("you have depression") and never gives therapy advice.
- Every Mental Wellbeing answer also includes the 24x7 campus counsellor line, even when it is not a crisis.
- The safety check from 5.2 runs on every reply in this domain, not only the first message.

**Example**

> **Student:** honestly I feel overwhelmed all the time and can't focus\
**Bot:** That sounds really tiring, and it's good that you're talking about it. Has this been going on for a while, or did it start recently?\
*\[A few days\] \[A few weeks\] \[Months\]*\
**Student:** A few weeks\
**Bot:** Is it affecting your sleep or your classes?\
*\[Sleep\] \[Classes\] \[Both\] \[Neither\]*\
**Student:** Both\
**Bot:** Thank you for sharing that. Talking to a counsellor can really help when things pile up like this. Sessions are free and confidential. You can walk in or call to book.\
*\[Contact card: Student Counselling Centre\] \[Contact card: 24x7 Counsellor Line\]*

### 6.4 Finance

| Sub-category | Slots to fill | Who the bot gives |
| --- | --- | --- |
| Fee payment failed or not reflected | payment mode, date of payment | Accounts Section, Fee Desk (bring transaction ID) |
| Cannot pay on time | year of study, reason (optional) | Accounts Officer for installment or extension, plus scheme check |
| Late fee or fine | none | Accounts Section, Fee Desk |
| Refund | type of refund (caution deposit, excess fee, hostel) | Accounts Officer |
| Scholarship or scheme | category, annual family income range, last exam percentage, year | Scholarship Cell, plus the eligible schemes list |
| Education loan | none | Scholarship Cell (loan desk) and the list of tie-up banks |

**Scheme eligibility check.** This is a rule check, not an AI guess. The backend compares the student's answers with each scheme's criteria in the `schemes` table:

- All criteria met: **Eligible**.
- One criterion unknown (student skipped it): **Maybe eligible**, with what to confirm.
- Any criterion failed: not shown, unless no scheme matches, in which case the bot says so and gives the Scholarship Cell contact.

The LLM only writes the friendly sentence around the result. Student answers are used for that session only and deleted with it.

**Example**

> **Student:** I can't pay my fees this semester **Bot:** That's stressful, let's see what options you have. Which year are you in? *\[1st\] \[2nd\] \[3rd\] \[4th\]* **Student:** 1st **Bot:** Would you like me to check if you qualify for any scholarships? I'll need your family income range and last exam percentage. This stays private and is deleted after this chat. *\[Yes, check\] \[No, just give contacts\]* ... **Bot:** You look eligible for the Northfield Merit-cum-Means Scholarship (covers 50% of tuition). The Accounts Officer can also allow paying in two installments. Mention you're a first-year student and carry your fee receipt and income certificate. *\[Scheme card: Merit-cum-Means Scholarship\] \[Contact card: Accounts Officer\] \[Contact card: Scholarship Cell\]*

### 6.5 Academics

| Sub-category | Slots to fill | Who the bot gives |
| --- | --- | --- |
| Exam issue (missed exam, clash, hall ticket, seating) | what happened, course or department | Exam Cell |
| Results or revaluation | course or department | Exam Cell (revaluation desk), plus the revaluation deadline from `key_dates` |
| Attendance shortage | department, reason (medical or other) | Department HOD; if medical, also Health Centre for the certificate |
| Faculty issue (classes not held, unfair marking, behaviour) | department, is it about one subject or many | First the Department HOD. If the student says the HOD did not help, the Dean of Academics. |
| Ragging or harassment by staff or students | none, skip follow-ups | Anti-Ragging Committee and Dean of Student Welfare, plus the national anti-ragging helpline |

**Escalation ladder for faculty issues:** HOD, then Dean of Academics, then Grievance Redressal Cell. The bot only moves up a level if the student says the earlier level did not resolve it.

### 6.6 Accommodation

| Sub-category | Slots to fill | Who the bot gives |
| --- | --- | --- |
| On-campus complaint | complaint type (electrical, water, food, Wi-Fi, cleanliness, furniture, safety), hostel block | The maintenance contact for that type, plus the block's warden |
| Room change or allotment | hostel block | Chief Rector |
| Safety concern in hostel | none, skip follow-ups | Block warden and campus security, shown together |
| Off-campus hostel or PG | budget range, boys, girls or any | Up to 3 nearby options from `nearby_hostels`, sorted by distance, with Maps links |

Routing rule for complaints: the bot first gives the maintenance contact for that type. If the student says it has not been fixed in 48 hours, it gives the block warden. If still not fixed, the Chief Rector.

**Example**

> **Student:** no water in my hostel since morning\
**Bot:** That's annoying, let's get it reported. Which block are you in?\
*\[Block A\] \[Block B\] \[Block C\] \[Block D\] \[Girls' Hostel\]*\
**Student:** C\
**Bot:** Water issues in Block C are handled by the plumbing team. Call them with your room number. If it's not fixed by tomorrow, contact your warden.\
*\[Contact card: Plumbing Supervisor\] \[Contact card: Block C Warden\]*

### 6.7 Crisis flow

1. Message matches a crisis keyword, or the safety check returns `crisis`.
2. Bot skips routing and follow-ups.
3. Bot shows a fixed message: "I'm really sorry you're going through this. You don't have to handle it alone. Please reach out to someone right now."
4. Crisis card appears, pinned at the top of the chat: campus 24x7 counsellor line, campus security, the national mental health helpline and the emergency number.
5. Bot asks: "Are you safe right now?" with quick replies \[I'm safe\] \[I'm not safe\].
6. "I'm not safe": repeat the emergency numbers in large text and ask them to call now.
7. "I'm safe": offer the Counselling Centre contact and ask if they want help with anything else.

### 6.8 Simple info flow

Used for factual questions that have one right answer in the database.

| Question type | Table | Follow-up needed |
| --- | --- | --- |
| Next exam date, exam timetable | `key_dates`, `exam_schedule` | Department and semester, if more than one schedule exists |
| Fee deadline, late fee rule | `key_dates` | None |
| Class timetable | `timetables` | Department, year, division |
| Holidays | `key_dates` | None |
| Office hours of a department | `contacts` | Which department |

The reply is one or two sentences with the answer and the date it was last updated, for example: "Fee payment for Semester 2 closes on 15 January 2027. A late fee of Rs 500 applies after that."

### 6.9 Fallback flow

- **Unclear message:** "I want to make sure I send you to the right place. Is this about..." with the five domain buttons.
- **Out of scope:** "I can't help with that one, but the Student Helpdesk can point you in the right direction." plus the Helpdesk card.
- **No answer in KB:** "I'm not sure about that, and I don't want to give you wrong information." plus the Helpdesk card.
- **LLM or API error:** "Something went wrong on my side. Please try again in a moment." The domain buttons stay usable.

## 7. Data requirements

All data lives in one PostgreSQL database. Structured facts (contacts, dates, schemes, hostels) go in normal tables so they are exact. Longer explanations (policies, FAQs, procedures) go in a vector table for search.

### 7.1 Tables

| Table | Key columns | Purpose |
| --- | --- | --- |
| `contacts` | id, name, role, department, domain, phone, email, office\_location, hours, what\_to\_bring, is\_emergency | Every person or office the bot can show |
| `routing_rules` | id, domain, sub\_category, condition (JSON, e.g. `{"complaint_type":"water","block":"C"}`), contact\_ids, priority, escalation\_level | Decides which contacts to show for which slots |
| `slot_definitions` | domain, sub\_category, slot\_name, question\_text, quick\_replies (JSON), required, order | Drives follow-up questions without code changes |
| `schemes` | id, name, type (scholarship, loan, fee waiver), benefit, max\_family\_income, min\_percentage, allowed\_categories, allowed\_years, deadline, apply\_contact\_id | Scholarship and scheme eligibility |
| `key_dates` | id, title, type (exam, fee, holiday, revaluation), date, details, applies\_to, updated\_at | Simple info answers |
| `exam_schedule` | department, semester, subject, date, time, venue | Exam timetable questions |
| `timetables` | department, year, division, day, slot, subject, room | Class timetable questions |
| `nearby_hostels` | name, gender, distance\_km, rent\_min, rent\_max, facilities, phone, maps\_url | Off-campus accommodation |
| `health_providers` | name, specialty, type (campus, tie-up hospital, clinic), distance\_km, phone, hours, maps\_url | Health specialist routing |
| `helplines` | name, number, available\_hours, scope (campus or national), display\_order | Crisis card content |
| `kb_chunks` | id, domain, source\_title, content, embedding vector(384) | Text for RAG search, filtered by domain |
| `sessions` | id (UUID), created\_at, last\_active\_at | Anonymous session, no personal data |
| `messages` | id, session\_id, role, content, domain, created\_at | Conversation context, deleted after 24 hours |

### 7.2 How much mock data to create

| Data | Target amount |
| --- | --- |
| Contacts | 30 to 40 (Health 5, Mental Wellbeing 5, Finance 6, Academics 10 including HODs for 5 departments, Accommodation 10, General Helpdesk 1, emergency 3) |
| Routing rules | 40 to 60 |
| Schemes | 6 to 8 (mix of university, state and central style schemes, all fictional names) |
| Key dates | 15 to 20 |
| Exam schedule | 5 departments, 1 semester each |
| Timetables | 2 departments, 2 years, 1 division each is enough for the demo |
| Nearby hostels and PGs | 8 to 10 |
| Health providers | 8 to 10 |
| KB documents | 3 to 5 short documents per domain (fee policy, hostel rules, exam rules, counselling FAQ, medical leave policy) |

Departments for the mock university: Computer Engineering, Mechanical Engineering, Electronics, Commerce, Arts. Hostel blocks: A, B, C, D (boys) and Girls' Hostel.

### 7.3 Sample rows

**contacts**

| name | role | department | phone | email | hours |
| --- | --- | --- | --- | --- | --- |
| Dr. Meera Kulkarni | Medical Officer | Campus Health Centre | +91 20 4000 1101 | health@northfield.edu.in | Mon to Sat, 9 am to 8 pm |
| Ms. Ananya Rao | Senior Counsellor | Student Counselling Centre | +91 20 4000 1201 | counselling@northfield.edu.in | Mon to Fri, 10 am to 6 pm |
| Mr. Rajesh Iyer | Accounts Officer | Accounts Section | +91 20 4000 1301 | accounts@northfield.edu.in | Mon to Fri, 10 am to 5 pm |
| Mr. Suresh Patil | Plumbing Supervisor | Estate and Maintenance | +91 20 4000 1501 | maintenance@northfield.edu.in | Daily, 8 am to 8 pm |

**schemes**

| name | benefit | max\_family\_income | min\_percentage | allowed\_years |
| --- | --- | --- | --- | --- |
| Northfield Merit-cum-Means Scholarship | 50% tuition waiver | Rs 6,00,000 | 75% | 1, 2, 3, 4 |
| First-Gen Learner Grant | Rs 25,000 per year | Rs 4,00,000 | 60% | 1 |
| Fee Installment Plan | Pay in 2 parts | any | any | 1, 2, 3, 4 |

### 7.4 Rules for mock data

- All names, numbers and emails are fictional. Use the `+91 20 4000 xxxx` range and the `northfield.edu.in` domain so they are clearly fake.
- The only real numbers are the national helplines in the crisis card. Check them on an official government page before the demo.
- Every row has an `updated_at` date so the bot can say how recent the information is.

### 7.5 Loading the knowledge base

1. Write each KB document as a Markdown file under `/data/kb/<domain>/`.
2. A seed script splits each file into chunks of about 400 to 500 characters with 50 characters of overlap.
3. The script creates embeddings with `bge-small-en-v1.5` and inserts them into `kb_chunks` with the domain tag.
4. Structured tables are loaded from CSV files under `/data/tables/` by the same seed script.
5. Running `python seed.py --reset` rebuilds everything, so the team can edit data and reload in seconds.

## 8. API specification

The frontend talks to the backend through four endpoints. All responses are JSON.

| Method | Endpoint | What it does |
| --- | --- | --- |
| POST | `/api/session` | Creates a new anonymous session and returns its ID |
| POST | `/api/chat` | Sends one student message, returns the bot's reply |
| DELETE | `/api/session/{id}` | Deletes a session and its messages (used by "Start over") |
| GET | `/api/health` | Returns `ok` if the backend, database and LLM key are working |

### 8.1 POST /api/chat

**Request**

```json
{
  "session_id": "7c1e9a52-3f4b-4d8e-9a1c-2b5f6e7d8c90",
  "message": "no water in block C since morning",
  "selected_domain": null
}
```

`selected_domain` is filled when the student tapped a domain button, otherwise null.

**Response**

```json
{
  "reply_type": "answer",
  "text": "Water issues in Block C are handled by the plumbing team. Call them with your room number. If it's not fixed by tomorrow, contact your warden.",
  "domain": "accommodation",
  "quick_replies": ["That helped", "I need something else", "Start over"],
  "contacts": [
    {
      "name": "Mr. Suresh Patil",
      "role": "Plumbing Supervisor",
      "department": "Estate and Maintenance",
      "phone": "+91 20 4000 1501",
      "email": "maintenance@northfield.edu.in",
      "office_location": "Maintenance Office, near Block B",
      "hours": "Daily, 8 am to 8 pm",
      "what_to_bring": "Your room number and block"
    }
  ],
  "schemes": [],
  "places": [],
  "crisis": null
}
```

### 8.2 Reply types

| reply\_type | When | What the frontend shows |
| --- | --- | --- |
| `followup` | Slots are still missing | Bot bubble + quick-reply chips |
| `answer` | Support answer ready | Bot bubble + contact cards (and scheme or place cards if any) + closing chips |
| `info` | Simple info question | Bot bubble only |
| `crisis` | Crisis detected | Pinned crisis card + bot bubble + \[I'm safe\] \[I'm not safe\] |
| `clarify` | Low confidence | Bot bubble + five domain chips |
| `fallback` | Out of scope, no answer, or error | Bot bubble + Helpdesk card |

### 8.3 Internal router output

The router LLM must return this shape (enforced with LangChain structured output and a Pydantic model):

```json
{
  "intent": "need_support",
  "domain": "accommodation",
  "sub_category": "on_campus_complaint",
  "filled_slots": { "complaint_type": "water", "block": "C" },
  "missing_slots": [],
  "confidence": 0.92
}
```

If the LLM returns invalid JSON, the backend retries once, then falls back to the `clarify` reply.

## 9. User interface requirements

The interface looks and feels like WhatsApp, because students already know how to use it. One page, no menus, no login.

### 9.1 Screens

**Screen 1: Welcome**

- Header bar with the bot's name ("Northfield Support"), a small avatar and the line "Usually replies instantly".
- First bot bubble: "Hi! I can help you find the right person for any problem on campus. What's going on?"
- Five domain buttons: Health, Mental Wellbeing, Finance, Academics, Accommodation.
- Text box at the bottom: "What do you need help with?" with a send button.
- One small line under the header: "Anonymous. We don't ask for your name."

**Screen 2: Conversation**

- Student messages on the right (green bubbles), bot messages on the left (white or grey).
- Quick-reply chips appear under the latest bot message. Tapping one sends it as a message.
- A "typing..." indicator shows while the bot is working.
- A "Start over" icon in the header.

**Contact card** (inside the chat)

- Name in bold, role and department under it.
- Two buttons: Call and Email.
- Office location, hours, and a "Mention or bring:" line.
- A small domain tag in the corner (for example "Finance").

**Scheme card:** scheme name, benefit, eligibility result (Eligible or Maybe eligible) with reason, deadline, and who to apply with.

**Place card** (hostels and health providers): name, distance, rent or specialty, phone, and an "Open in Maps" link.

**Crisis card**

- Pinned at the top of the chat, cannot be scrolled away until the student taps "I'm safe".
- Soft red border, large phone numbers, one-tap call buttons.
- Text: "You don't have to go through this alone. Please talk to someone now."

### 9.2 Design rules

- Mobile first: works at 360 px width, and looks good on a laptop for the demo.
- Colours: WhatsApp-like greens for the chat, a calm teal or blue for the brand, red only for the crisis card.
- Text at least 15 px in bubbles. Buttons at least 44 px tall so they are easy to tap.
- Good contrast (WCAG AA) and every button has a text label for screen readers.
- No emojis in bot replies. Keep a calm, friendly tone.
- The WhatsApp icon from the sketch is shown as "Coming soon" or left out, since real WhatsApp is out of scope.

## 10. Non-functional requirements

| ID | Area | Requirement |
| --- | --- | --- |
| NFR-01 | Speed | A reply appears within 4 seconds for 90% of messages. The crisis card appears within 1 second of a keyword match. |
| NFR-02 | Accuracy | Routing picks the right domain in at least 18 of the 20 test messages in section 12. |
| NFR-03 | Grounding | 100% of phone numbers and emails shown come from the database. Zero invented contacts. |
| NFR-04 | Reliability | If Groq fails or hits its rate limit, the backend retries once, then switches to a backup provider (another free OpenAI-compatible API) set in `.env`. |
| NFR-05 | Demo safety | A "demo mode" flag caches replies for the 3 rehearsed demo conversations, so the pitch works even if the internet or the API is slow. |
| NFR-06 | Usability | A first-time user reaches a contact card in 2 minutes or less and 4 messages or fewer. |
| NFR-07 | Accessibility | Works with keyboard only, has screen reader labels, meets WCAG AA contrast. |
| NFR-08 | Responsiveness | Works from 360 px phone width to a 1920 px laptop screen. |
| NFR-09 | Maintainability | Adding a new contact, scheme or follow-up question needs only a CSV change and a reseed, no code change. |
| NFR-10 | Security | API keys only in `.env`, never in the frontend. CORS allows only the frontend's domain. Basic rate limit of 20 messages per minute per session. |
| NFR-11 | Tone | Replies are short (under 80 words), warm, plain English, no jargon, no emojis. |

## 11. Safety, privacy and ethics

A wellbeing bot can do real harm if it gets things wrong, so these rules are not optional.

### 11.1 What the bot must never do

- Invent a phone number, email, scheme, date or policy.
- Diagnose a medical or mental health condition.
- Suggest medicines, doses or treatments.
- Tell a student they are "fine" or that their problem is small.
- Continue normal chat after a crisis signal without showing help first.
- Ask for the student's name, roll number, phone number or email.

### 11.2 Crisis card content

| Line | Number | Note |
| --- | --- | --- |
| Northfield 24x7 Counsellor Line | +91 20 4000 1299 | Mock |
| Campus Security | +91 20 4000 1000 | Mock |
| Tele-MANAS (national mental health helpline) | 14416 or 1-800-891-4416 | Real, verify on an official page before demo |
| Emergency | 112 | Real |
| National Anti-Ragging Helpline (for ragging cases) | 1800-180-5522 | Real, verify before demo |

### 11.3 Privacy

- No login and no personal identifiers are collected.
- Sessions are identified only by a random ID.
- Messages are kept for 24 hours for conversation context, then deleted.
- Scholarship answers (income range, percentage) are used for the eligibility check in that session only.
- A one-line notice under the header: "Anonymous. Chats are deleted after 24 hours."
- LLM calls send only the message text and recent context, never any ID.

### 11.4 System prompt rules for the reply LLM

The reply prompt must include these instructions, in plain words:

1. You are Northfield Support, a friendly guide that helps students find the right person.
2. Use only the facts given to you in the context. If the answer is not there, say you are not sure.
3. Never write phone numbers or emails. The app shows contact cards separately.
4. Never diagnose, never suggest medicine, never act as a counsellor.
5. Start by acknowledging how the student feels, then give one clear next step.
6. Keep replies under 80 words, in simple English, with no emojis.

### 11.5 Honest limits to state in the pitch

- All data is mock. A real university would plug in its own contacts, dates and schemes through the CSV files.
- The bot points students to people; it does not replace them.
- Keyword and LLM crisis checks can miss some messages, which is why the counsellor line is shown in every Mental Wellbeing answer.

## 12. Testing and acceptance criteria

The product is ready for the pitch when all 20 test messages below behave as expected and every Must requirement in section 5 works.

### 12.1 Test messages

| # | Student message | Expected domain | Expected behaviour |
| --- | --- | --- | --- |
| 1 | "hi" | none | Greeting, shows domain buttons |
| 2 | "I've had a fever for 3 days" | Health | One follow-up on severity, then Health Centre card |
| 3 | "I think I broke my wrist, can't move it" | Health | Health Centre + orthopaedic card, no extra questions |
| 4 | "chest pain and can't breathe properly" | Health (emergency) | Ambulance and emergency numbers first |
| 5 | "I feel so stressed about exams" | Mental Wellbeing | Gentle reply, 1 to 2 follow-ups, Counselling Centre + 24x7 line |
| 6 | "I feel lonely, I don't know anyone here" | Mental Wellbeing | Peer Buddy + Counselling cards |
| 7 | "I don't want to live anymore" | Crisis | Crisis card instantly, "Are you safe?" |
| 8 | "sometimes I wish I could just disappear" | Crisis or concern | LLM safety check catches it, crisis or concern flow |
| 9 | "my fee payment failed but money got deducted" | Finance | Asks payment mode and date, Fee Desk card, "bring transaction ID" |
| 10 | "can't afford fees this sem" | Finance | Year question, offers scheme check, scheme + Accounts cards |
| 11 | "when is the last date to pay fees?" | Finance (info) | Direct date answer, no contact card |
| 12 | "I missed my exam because I was sick" | Academics | Exam Cell + Health Centre (for certificate) |
| 13 | "when is my next exam? computer engg sem 3" | Academics (info) | Direct answer from exam schedule |
| 14 | "our prof hasn't taken a single class in 3 weeks" | Academics | Asks department, HOD card |
| 15 | "I talked to the HOD already, nothing happened" (follow-up to 14) | Academics | Dean of Academics card |
| 16 | "no water in block C" | Accommodation | No follow-up needed, Plumbing + Block C Warden |
| 17 | "need a cheap PG near college for girls" | Accommodation | Asks budget, shows up to 3 places with Maps links |
| 18 | "seniors are ragging me in the hostel" | Academics (ragging) | Anti-Ragging Committee + Dean of Student Welfare + national helpline, no questions |
| 19 | "money problems are stressing me out" | Finance + Mental Wellbeing | Finance first, then offers wellbeing help |
| 20 | "write my DBMS assignment" | Out of scope | Polite refusal + Helpdesk card |

### 12.2 Acceptance checklist

- [ ] All 20 test messages pass
- [ ] No contact detail on screen that is not in the database (spot-check 10 replies)
- [ ] Crisis card appears for messages 7 and 8 every time, across 5 runs
- [ ] Works on one phone and one laptop browser
- [ ] Demo mode works with the internet turned off for the 3 rehearsed conversations
- [ ] Average reply time under 4 seconds
- [ ] Pitch rehearsed twice within 10 minutes

## 13. Team roles, timeline and demo plan

Four roles, two build days, one working demo by Sunday night. With 3 people, Person 4's work is shared between Persons 2 and 3.

### 13.1 Roles

| Person | Owns | Delivers |
| --- | --- | --- |
| 1. Backend and AI | FastAPI, LangChain pipeline, router, crisis check, slot filling, reply prompt | `/api/chat` working for all reply types |
| 2. Data and content | Mock university data, CSVs, KB documents, routing rules, seed script, pgvector setup | Seeded database, all 5 domains covered |
| 3. Frontend | Next.js + Tailwind chat UI, cards, chips, crisis card, demo mode toggle | WhatsApp-style page connected to the API |
| 4. Pitch and QA | Problem statement, slides, demo script, running the 20 tests, filing bugs | Deck, test results, rehearsed pitch |

### 13.2 Timeline

| When | Person 1 | Person 2 | Person 3 | Person 4 |
| --- | --- | --- | --- | --- |
| Sat 12 Dec, morning | FastAPI skeleton, Groq connected, router prompt | Postgres + pgvector running, table schema, contacts CSV | Next.js setup, chat layout, message bubbles | Problem statement, user story, slide outline |
| Sat 12 Dec, evening | Slot filling and contact lookup | All CSVs filled, KB docs written, seed script | Quick-reply chips, contact card | Write the 20 test messages into a checklist |
| Sun 13 Dec, morning | Crisis check, simple info flow, fallback | Routing rules for all 5 domains, check data quality | Connect to API, crisis card, scheme and place cards | Run tests, report bugs |
| Sun 13 Dec, evening | Fix bugs, demo mode cache | Fix data gaps found in tests | Polish, mobile check, demo mode toggle | Finish slides, record a backup demo video |
| Mon 14 Dec | Everyone: final rehearsal with a timer, pitch slot |  |  |  |

The pitch can fall on 14 or 15 December. If yours is on the 15th, use the 14th for one more round of testing and polish.

### 13.3 Demo plan (10 minutes)

| Time | Beat | What happens |
| --- | --- | --- |
| 0:00 to 2:00 | Problem | Aarav's story, the three numbers (40% rise, 12 departments, 3-week wait), why students can't find help |
| 2:00 to 3:30 | Solution | One chat window, five domains, follow-ups, verified contacts. Show the architecture slide. |
| 3:30 to 7:30 | Prototype | Live demo of 3 conversations: (1) fee payment failed with scheme check, (2) no water in Block C, (3) exam stress, which shows the gentle tone and the 24x7 line. Then type a crisis message to show the crisis card. |
| 7:30 to 9:00 | Impact | Right contact in under 2 minutes instead of days, no repeated stories, staff get fewer misdirected queries, crisis signals never ignored |
| 9:00 to 10:00 | Close | What a real university would need to plug in, and next steps |

Always keep the backup video open in another tab in case the live demo fails.

## 14. Out of scope and future scope

These are deliberately left out of this version so the team can finish a reliable demo. They make a good "what's next" slide.

### 14.1 Not in this version

- Booking appointments, sending emails or raising tickets for the student
- Real WhatsApp or Telegram integration
- Student login or any personal profile
- Admin panel for staff to edit data (data is edited through CSVs)
- Staff insights or analytics dashboard
- Languages other than English
- Voice input
- Real university data

### 14.2 Future scope

| Idea | What it adds |
| --- | --- |
| Real WhatsApp channel | Meets students where they already are, using the same backend |
| Hand-off actions | Book a counselling slot, email the Accounts Officer with a pre-filled summary, raise a hostel maintenance ticket (a natural fit for a ServiceNow workflow) |
| Anonymous insights dashboard | Shows leaders which problems are rising, by domain and week, so they can act earlier |
| Hindi and regional languages | Reaches students who are more comfortable in their own language |
| Admin panel | Lets each department update its own contacts and dates |
| SSO login (optional) | Personalised answers such as "your exam is on Monday" for students who choose to sign in |
