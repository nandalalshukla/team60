"""The message pipeline (SRS 4.2 and 6.1). One entry point: Pipeline.handle().

Order for every message:
  1. Keyword guardrails      crisis / prompt injection / medical emergency (instant, offline)
  2. Chips and quick replies I'm safe, Start over, answers to our own questions (no LLM)
  3. Safety LLM + router LLM run in parallel to save time
  4. Ask a follow-up, answer an info question, or look up contacts by rule
  5. Reply LLM writes the sentence; cards come from database rows only

Nothing user-facing is hardcoded here: texts and flows come from content/*.toml,
slots / rules / contacts / departments from the database.
"""

import asyncio
import logging
from datetime import date
from typing import Literal
from uuid import UUID

from app.api.schemas import ChatResponse, Contact, Helpline, Place, QuickReply, Scheme, SchemeResult
from app.core.config import Settings
from app.core.content import Chip, Content, key, split_key
from app.core.llm import LLMNotConfigured, LLMServices
from app.db.repo import Repo
from app.pipeline import crisis, info
from app.pipeline.eligibility import evaluate_schemes, resolve_range
from app.pipeline.retrieval import KBRetriever
from app.pipeline.router import RouterOutput, router_inputs
from app.pipeline.rules import max_step, select
from app.pipeline.slots import SlotDef, clean_slots, match_quick_reply, next_missing
from app.pipeline.state import ConversationState, LastAnswer, PendingInfo, Turn
from app.pipeline.text import asks_about_support, contains_contact_details, normalize, sanitize_reply

log = logging.getLogger(__name__)

SHORT_ANSWER_WORDS = 6  # free-text slot answers up to this length are accepted without the LLM


def qr(label: str, value: str) -> QuickReply:
    return QuickReply(label=label, value=value)


def chip_qr(chip: Chip) -> QuickReply:
    return QuickReply(label=chip.label, value=chip.value)


def is_chip(norm: str, chip: Chip) -> bool:
    return norm in (normalize(chip.label), normalize(chip.value))


class Pipeline:
    def __init__(
        self,
        repo: Repo,
        llm: LLMServices,
        settings: Settings,
        content: Content,
        embeddings=None,
        today: date | None = None,
    ):
        self.repo = repo
        self.llm = llm
        self.s = settings
        self.c = content
        self.tax = content.taxonomy
        self.flows = content.taxonomy.flows
        self.msg = content.bot.messages
        self.chips = content.bot.chips
        self.embeddings = embeddings
        self._today = today

    @property
    def today(self) -> date:
        return self._today or date.today()

    # ================================================================ entry point

    async def handle(
        self,
        session_id: UUID,
        message: str,
        selected_domain: str | None = None,
        *,
        attachments: list[dict[str, str]] | None = None,
    ) -> ChatResponse:
        state = await self.repo.load_state(session_id)
        history = await self.repo.recent_messages(session_id, self.s.history_messages)
        before = state.model_copy(deep=True)
        try:
            resp = await self.process(state, history, message, selected_domain, attachments=attachments)
        except Exception as exc:
            # SRS 6.9: any LLM/API/DB error -> friendly message, domain buttons stay usable.
            if isinstance(exc, LLMNotConfigured):
                log.warning("LLM API key not set: free-text messages need the LLM")
            else:
                log.exception("pipeline failed")
            state = before
            resp = ChatResponse(reply_type="fallback", text=self.msg.error, quick_replies=self.domain_chips())
        await self.repo.add_message(session_id, "user", message if message.strip() else "Shared an attachment.", state.domain)
        await self.repo.add_message(session_id, "assistant", resp.text, resp.domain, resp.reply_type)
        await self.repo.save_state(session_id, state)
        return resp

    async def process(
        self,
        state: ConversationState,
        history: list[Turn],
        message: str,
        selected_domain: str | None,
        *,
        attachments: list[dict[str, str]] | None = None,
    ) -> ChatResponse:
        text = message.strip()
        norm = normalize(text)
        answers = self.c.bot.safety_answers
        lock = selected_domain if selected_domain in self.tax.chip_domains else None

        # ---- Step 1: crisis keywords run before anything else (FR-10, FR-11).
        if crisis.keyword_crisis(self.c, text):
            return await self._crisis(state, self.c.bot.crisis.first)

        # ---- On the crisis path we do not continue normally (FR-15, SRS 6.7).
        if state.crisis_active:
            if norm in answers.safe or is_chip(norm, self.chips.safe):
                return await self._after_safe(state)
            if norm in answers.not_safe or is_chip(norm, self.chips.not_safe):
                return await self._crisis(state, self.c.bot.crisis.urgent)
            if await self._safety(text, history) == "crisis":
                return await self._crisis(state, self.c.bot.crisis.first)
            return await self._crisis(state, self.c.bot.crisis.reask)

        if state.awaiting_safety:  # answer to "Are you safe?" after a concern reply
            if asks_about_support(text):
                return await self._concern(state)
            state.awaiting_safety = False
            if norm in answers.not_safe or is_chip(norm, self.chips.not_safe):
                return await self._crisis(state, self.c.bot.crisis.urgent)
            if norm in answers.safe or is_chip(norm, self.chips.safe):
                return await self._after_safe(state)

        # ---- Attempts to change the bot's instructions never reach the LLM.
        if crisis.prompt_injection(self.c, text):
            return await self._helpdesk_fallback(self.msg.out_of_scope)

        if crisis.keyword_medical_emergency(self.c, text):
            state.start_topic(*split_key(self.flows.medical_emergency))
            return await self._answer(state, history, text)

        if not attachments and asks_about_support(text):
            return self._introduce(lock or state.domain)

        if attachments:
            try:
                context = await self.llm.attachment_context(text, attachments)
            except Exception as exc:
                log.warning("Attachment analysis failed (%s)", type(exc).__name__)
                return ChatResponse(reply_type="fallback", text=self.msg.attachment_error)
            if crisis.prompt_injection(self.c, context):
                return await self._helpdesk_fallback(self.msg.out_of_scope)
            text = f"{text or 'Help me find student support for this.'}\n\nContext from the attached material: {context}"
            norm = normalize(text)

        # ---- Fixed chips: no LLM needed.
        if is_chip(norm, self.chips.start_over):
            state.reset_flow()
            return ChatResponse(reply_type="clarify", text=self.msg.welcome, quick_replies=self.domain_chips())
        if is_chip(norm, self.chips.that_helped):
            state.reset_flow()
            return ChatResponse(reply_type="info", text=self.msg.glad, quick_replies=self.after_chips())
        if is_chip(norm, self.chips.something_else):
            state.reset_flow()
            return ChatResponse(reply_type="clarify", text=self.msg.something_else, quick_replies=self.domain_chips())
        if is_chip(norm, self.chips.talk_to_counsellor) or norm in {"id like to speak to someone", "i want to talk to a counsellor"}:
            if lock and lock != "mental_wellbeing":
                return self._offer_switch(lock, "mental_wellbeing")
            return await self._counsellor_handoff(state)
        if is_chip(norm, self.chips.prepare_message):
            return self._prepare_message(state)
        if is_chip(norm, self.chips.still_unresolved) and state.last_answer:
            return await self._escalate(state, history, text)
        if norm in {"an assignment deadline", "assignment deadline", "assignment extension"}:
            if lock and lock != "academics":
                return self._offer_switch(lock, "academics")
            return self._coursework_deadline(state)
        if state.coursework_deadline == "waiting":
            if norm in {"deadline upcoming", "its still ahead", "still ahead"}:
                return self._coursework_deadline(state, "upcoming")
            if norm in {"deadline passed", "its already passed", "already passed"}:
                return self._coursework_deadline(state, "passed")
        if state.secondary_domain and (
            norm == normalize(self.offer_chip(state.secondary_domain).label) or is_chip(norm, self.chips.offer_second)
        ):
            target, state.secondary_domain = state.secondary_domain, None
            return self._choose_domain(state, target)

        # ---- Domain button (FR-03): skip the router, ask what it's about.
        # Only a button press (message = domain label/key) picks a domain. A UI may keep sending
        # selected_domain with later messages; re-picking then would loop on the same question.
        picked = self.domain_from_text(text)
        if picked:
            return self._choose_domain(state, picked)

        # ---- Answers to our own questions: no LLM needed.
        if state.awaiting_sub_category and state.domain:
            sub = self.sub_from_text(state.domain, text)
            if sub:
                state.sub_category = sub
                state.awaiting_sub_category = False
                return await self._continue_support(state, history, text)

        if state.pending_slot and state.domain and state.sub_category:
            defs = await self.repo.slot_defs(state.domain, state.sub_category)
            current = next((d for d in defs if d.slot_name == state.pending_slot), None)
            if is_chip(norm, self.chips.skip):  # FR-34
                state.skipped_slots.append(state.pending_slot)
                state.pending_slot = None
                return await self._continue_support(state, history, text)
            value = self._direct_slot_answer(current, text)
            if value is not None:
                state.filled_slots[state.pending_slot] = value
                state.pending_slot = None
                return await self._continue_support(state, history, text)

        if state.pending_info:
            departments = await self.repo.departments()
            value = info.fill_param(state.pending_info.asking, text, departments, self.tax.department_aliases)
            if value:
                pending, state.pending_info = state.pending_info, None
                return await self._info(state, history, text, pending.topic, {**pending.params, pending.asking: value})

        # ---- Physical emergency: ambulance numbers first, no questions (SRS 6.2).
        if crisis.keyword_medical_emergency(self.c, text):
            state.start_topic(*split_key(self.flows.medical_emergency))
            return await self._answer(state, history, text)

        # ---- Step 2: safety check (layer 2) and router, in parallel.
        inputs = router_inputs(self.tax, await self.repo.slot_catalog(), await self.repo.departments(), state)
        safety, route = await asyncio.gather(self._safety(text, history), self.llm.route(text, history, inputs))
        if safety == "crisis":
            return await self._crisis(state, self.c.bot.crisis.first)
        if safety == "concern" and not state.concern_shown:
            return await self._concern(state)
        if route is None:  # invalid output from every model (SRS 8.3)
            if (lock or state.domain) == "mental_wellbeing":
                return await self._wellbeing_chat(state, history, text, safety)
            return self._clarify()
        return await self._dispatch(state, history, text, route, lock, safety=safety)

    def _direct_slot_answer(self, defn: SlotDef | None, text: str) -> str | None:
        """A chip value, or a short free-text answer to a slot that has no chips."""
        if defn is None:
            return None
        if defn.quick_replies:
            return match_quick_reply(defn, text)
        if len(text.split()) <= SHORT_ANSWER_WORDS:
            return text.strip()
        return None

    # ================================================================ routing

    async def _dispatch(
        self, state: ConversationState, history: list[Turn], text: str, route: RouterOutput, lock: str | None = None,
        *, safety: str = "none",
    ) -> ChatResponse:
        """lock = the topic tab the student is chatting in (selected_domain), if any."""
        if route.intent == "about":
            return self._introduce(lock or state.domain)
        if route.intent == "greeting":
            if set(normalize(text).split()) & set(self.c.bot.safety_answers.thanks_words):
                return ChatResponse(reply_type="info", text=self.msg.thanks, quick_replies=self.after_chips())
            return ChatResponse(reply_type="clarify", text=self.msg.welcome, quick_replies=self.domain_chips())

        if route.intent == "out_of_scope":  # FR-24
            return await self._helpdesk_fallback(self.msg.out_of_scope)

        if route.escalate and state.last_answer:  # SRS 6.5 escalation ladder
            return await self._escalate(state, history, text)

        # Each topic tab is its own chat: a question about another topic is not answered here.
        target = {"wellbeing_chat": "mental_wellbeing", "coursework_deadline": "academics"}.get(route.intent, route.domain)
        if lock and route.confidence >= 0.6 and target in self.tax.chip_domains and target != lock:
            return self._offer_switch(lock, target)

        if route.intent == "wellbeing_chat":
            return await self._wellbeing_chat(state, history, text, safety)
        if route.intent == "coursework_deadline":
            return self._coursework_deadline(state, route.deadline_status)

        if route.intent == "simple_info":
            departments = await self.repo.departments()
            params = info.extract_params(text, route.params(), departments, self.tax.department_aliases)
            topic = route.info_topic if route.info_topic in self.tax.info_topics else "policy"
            return await self._info(state, history, text, topic, params, route.domain)

        # need_support
        if route.domain not in self.tax.chip_domains or route.confidence < 0.6:  # FR-21
            if state.pending_slot and state.domain and state.sub_category:
                definitions = await self.repo.slot_defs(state.domain, state.sub_category)
                pending = next((definition for definition in definitions if definition.slot_name == state.pending_slot), None)
                if pending:
                    return self._ask(state, pending, repeat=True)
            domain = lock or state.domain or route.domain
            return self._choose_domain(state, domain) if domain in self.tax.chip_domains else self._clarify()

        sub = route.sub_category if self.tax.has(route.domain, route.sub_category) else None
        same_topic = route.domain == state.domain and state.sub_category is not None and sub in (None, state.sub_category)

        if same_topic:
            defs = await self.repo.slot_defs(state.domain, state.sub_category)
            state.filled_slots.update(clean_slots(defs, route.slots()))
            if state.pending_slot and state.pending_slot not in state.filled_slots:
                # The student replied to our question with something we can't map to a
                # chip: ask the same question again (does not count as a new question).
                return self._ask(state, next(d for d in defs if d.slot_name == state.pending_slot), repeat=True)
            state.pending_slot = None
        else:
            state.start_topic(route.domain, sub)
            if sub:
                state.filled_slots = clean_slots(await self.repo.slot_defs(route.domain, sub), route.slots())

        if route.secondary_domain in self.tax.chip_domains and route.secondary_domain != state.domain:  # FR-22
            state.secondary_domain = route.secondary_domain

        if state.sub_category is None:
            return self._choose_domain(state, state.domain, keep_secondary=True)
        if key(state.domain, state.sub_category) == self.flows.medical_emergency:
            return await self._answer(state, history, text)
        return await self._continue_support(state, history, text)

    def _choose_domain(self, state: ConversationState, domain: str, keep_secondary: bool = False) -> ChatResponse:
        secondary = state.secondary_domain if keep_secondary else None
        state.start_topic(domain, None)
        state.secondary_domain = secondary
        state.awaiting_sub_category = True
        d = self.tax.domains[domain]
        chips = [qr(sc.label, sub) for sub, sc in d.sub_categories.items()]
        return ChatResponse(reply_type="followup", text=d.ask, domain=domain, quick_replies=chips)

    def _offer_switch(self, current: str, target: str) -> ChatResponse:
        label, chip = self.tax.domains[target].label, self.chips.switch_topic
        text = self.msg.switch_topic.format(label=label, current=self.tax.domains[current].label)
        quick = qr(chip.label.format(label=label), chip.value.format(domain=target))
        return ChatResponse(reply_type="clarify", text=text, domain=current, quick_replies=[quick])

    def _clarify(self) -> ChatResponse:
        return ChatResponse(reply_type="clarify", text=self.msg.clarify, quick_replies=self.domain_chips())

    def _introduce(self, domain: str | None) -> ChatResponse:
        area = self.tax.chip_domains.get(domain)
        if area and area.agent_name:
            text = self.msg.about_agent.format(agent_name=area.agent_name, topic=area.label.lower(), examples=area.support_examples)
            return ChatResponse(reply_type="info", text=text, domain=domain)
        return ChatResponse(reply_type="info", text=self.msg.about, quick_replies=self.domain_chips())

    async def _wellbeing_chat(self, state: ConversationState, history: list[Turn], text: str, safety: str) -> ChatResponse:
        if state.domain != "mental_wellbeing":
            state.start_topic("mental_wellbeing", None)
        reply = self.msg.wellbeing_check_in
        if safety == "none":
            try:
                generated = sanitize_reply(await self.llm.wellbeing(text, history))
                if generated and not contains_contact_details(generated):
                    reply = generated
            except Exception as exc:
                log.warning("Wellbeing response unavailable (%s)", type(exc).__name__)
        return ChatResponse(
            reply_type="followup", text=reply, domain="mental_wellbeing",
            quick_replies=[chip_qr(self.chips.talk_to_counsellor)],
        )

    async def _counsellor_handoff(self, state: ConversationState, text: str | None = None) -> ChatResponse:
        if state.domain != "mental_wellbeing":
            state.start_topic("mental_wellbeing", None)
        contacts = await self.repo.contacts_by_ids(self.flows.wellbeing_contacts.after_safe)
        return ChatResponse(
            reply_type="answer", text=text or self.msg.counsellor_handoff, domain="mental_wellbeing",
            contacts=[Contact.model_validate(contact) for contact in contacts],
            quick_replies=[chip_qr(self.chips.prepare_message)],
        )

    def _coursework_deadline(self, state: ConversationState, status: Literal["upcoming", "passed"] | None = None) -> ChatResponse:
        if not state.coursework_deadline:
            state.start_topic("academics", None)
        state.coursework_deadline = status or "waiting"
        if not status:
            return ChatResponse(
                reply_type="followup", text=self.msg.coursework_question, domain="academics",
                quick_replies=[qr("It’s still ahead", "deadline_upcoming"), qr("It’s already passed", "deadline_passed")],
            )
        return ChatResponse(
            reply_type="answer", domain="academics",
            text=self.msg.coursework_upcoming if status == "upcoming" else self.msg.coursework_passed,
            quick_replies=[chip_qr(self.chips.prepare_message), *self.after_chips()],
        )

    def _prepare_message(self, state: ConversationState) -> ChatResponse:
        if state.coursework_deadline == "upcoming":
            draft = "Hi, I’m writing about [assignment] for [course], due on [date]. Would it be possible to submit on [proposed date]? Please let me know if there is a process I should follow. Thank you."
        elif state.coursework_deadline == "passed":
            draft = "Hi, I missed the deadline for [assignment] in [course]. I can submit by [proposed date]. Could you let me know whether late submission is possible and what steps I should follow? Thank you."
        elif state.domain == "mental_wellbeing":
            draft = "Hello, I’m a student and would like to arrange a first counselling appointment. Could you let me know how to book and whether I need to bring anything? Thank you."
        elif state.last_answer:
            area = self.tax.domains.get(state.last_answer.domain)
            category = area.sub_categories.get(state.last_answer.sub_category) if area else None
            topic = category.label if category else "a campus matter"
            draft = f"Hello, I’m a student looking for help with {topic.lower()}. My main concern is [brief description], and I’d like help with [what you need]. Could you tell me the next step and what I should bring or submit? Thank you."
        else:
            return self._clarify()
        quick = [chip_qr(self.chips.still_unresolved)] if state.last_answer else []
        return ChatResponse(reply_type="info", text=self.msg.draft_intro, domain=state.domain, draft=draft, quick_replies=quick)

    # ================================================================ follow-ups

    async def _continue_support(self, state: ConversationState, history: list[Turn], text: str) -> ChatResponse:
        """Ask the next missing slot, or answer when done / out of questions (FR-31, FR-32)."""
        for h in self.flows.handoffs:  # e.g. "can't pay" + "yes, check" -> scholarship questions
            if (
                key(state.domain, state.sub_category) == h.from_
                and state.filled_slots.get(h.slot, "").lower() == h.value.lower()
            ):
                state.handoff_from = state.sub_category
                state.domain, state.sub_category = split_key(h.to)
                state.questions_asked = 0  # the student opted in to these questions

        uncapped = key(state.domain, state.sub_category) in self.flows.uncapped
        defs = await self.repo.slot_defs(state.domain, state.sub_category)
        nxt = next_missing(defs, state.filled_slots, state.skipped_slots, include_optional=uncapped)
        if nxt and (uncapped or state.questions_asked < self.flows.max_followups):
            return self._ask(state, nxt)

        state.pending_slot = None
        return await self._answer(state, history, text)

    def _ask(self, state: ConversationState, slot: SlotDef, repeat: bool = False) -> ChatResponse:
        question = slot.question_text
        intro = self.flows.intros.get(key(state.domain, state.sub_category))
        if intro and state.questions_asked == 0 and not repeat:
            question = f"{intro} {question}"
        if not repeat:
            state.questions_asked += 1
        state.pending_slot = slot.slot_name
        chips = [qr(q.label, q.value) for q in slot.quick_replies] + [chip_qr(self.chips.skip)]
        return ChatResponse(reply_type="followup", text=question, domain=state.domain, quick_replies=chips)

    # ================================================================ answers

    async def _answer(self, state: ConversationState, history: list[Turn], text: str, escalated: bool = False) -> ChatResponse:
        domain, sub, slots = state.domain, state.sub_category, state.filled_slots
        k = key(domain, sub)

        # Contacts are chosen by rules in the database, never by the LLM (FR-41).
        rules = await self.repo.rules_for(domain, sub)
        ids, notes = select(rules, slots, state.escalation_step, self.flows.max_contacts)
        if state.handoff_from:  # e.g. Accounts Officer from "can't pay" + Scholarship Cell
            extra, extra_notes = select(await self.repo.rules_for(domain, state.handoff_from), slots, 0, self.flows.max_contacts)
            ids += [i for i in extra if i not in ids]
            notes += extra_notes
        ids += [i for i in self.flows.always_include.get(domain, []) if i not in ids]  # SRS 6.3: 24x7 line
        contacts = await self.repo.contacts_by_ids(ids)

        if k == self.flows.medical_emergency:
            emergency = await self.repo.emergency_contacts()
            contacts = emergency + [c for c in contacts if c["id"] not in {e["id"] for e in emergency}]
        if show_for := self.flows.helplines.get(k):  # e.g. national anti-ragging helpline
            shown = {c["phone"] for c in contacts}
            contacts += [self._helpline_contact(h, domain) for h in await self.repo.helplines(show_for) if h["number"] not in shown]

        schemes = await self._schemes(k, slots)
        places = await self._places(k, slots)

        if not contacts and not schemes and not places:  # FR-45: never guess
            return await self._helpdesk_fallback(self.msg.not_sure)

        kb_docs = await self._kb(f"{text} {' '.join(slots.values())}", domain)
        facts = self._facts(state, contacts, notes, schemes, places, kb_docs, escalated, rules)
        reply = await self._write(text, history, facts, domain, contacts, schemes, places)

        quick = self.closing_chips()
        if contacts and k != self.flows.medical_emergency:
            quick = [chip_qr(self.chips.prepare_message), chip_qr(self.chips.still_unresolved), *quick]
        if state.secondary_domain:
            offer = self.offer_chip(state.secondary_domain)
            reply += " " + self.msg.offer_second.format(phrase=self.tax.domains[state.secondary_domain].offer)
            quick = [offer] + quick

        state.last_answer = LastAnswer(domain=domain, sub_category=sub, filled_slots=dict(slots))
        state.pending_slot = None
        state.awaiting_sub_category = False
        return ChatResponse(
            reply_type="answer",
            text=reply,
            domain=domain,
            quick_replies=quick,
            contacts=[Contact.model_validate(c) for c in contacts],
            schemes=schemes,
            places=places,
        )

    async def _escalate(self, state: ConversationState, history: list[Turn], text: str) -> ChatResponse:
        la = state.last_answer
        rules = await self.repo.rules_for(la.domain, la.sub_category)
        if state.escalation_step >= max_step(rules):
            if la.domain == "mental_wellbeing":
                return await self._counsellor_handoff(state, self.msg.counsellor_followup)
            return await self._helpdesk_fallback(self.msg.escalation_exhausted)
        state.escalation_step += 1
        state.domain, state.sub_category, state.filled_slots = la.domain, la.sub_category, dict(la.filled_slots)
        return await self._answer(state, history, text, escalated=True)

    async def _schemes(self, k: str, slots: dict[str, str]) -> list[SchemeResult]:
        if k != self.flows.schemes.sub_category:
            return []
        results = evaluate_schemes(await self.repo.schemes(), slots, self.tax.ranges)[:3]
        return [
            SchemeResult(scheme=Scheme.model_validate({**r.scheme, "id": str(r.scheme["id"])}), status=r.status, reason=r.reason)
            for r in results
        ]

    async def _places(self, k: str, slots: dict[str, str]) -> list[Place]:
        hostels, spec = self.flows.hostels, self.flows.specialists
        if k == hostels.sub_category:  # FR-47
            gender = (slots.get(hostels.gender_slot) or "").lower() or None
            budget = resolve_range(hostels.budget_slot, slots.get(hostels.budget_slot), self.tax.ranges)
            budget_max = budget[1] if budget and budget[1] != float("inf") else None
            rows = await self.repo.nearby_hostels(gender, budget_max)
            return [
                Place(
                    id=str(r["id"]),
                    name=r["name"],
                    kind="hostel",
                    detail=f"Rs {r['rent_min']:,} to Rs {r['rent_max']:,} per month",
                    distance_km=float(r["distance_km"]),
                    phone=r["phone"],
                    maps_url=r.get("maps_url"),
                    note=r.get("facilities"),
                )
                for r in rows
            ]
        if k == spec.sub_category and slots.get(spec.slot):
            value = slots[spec.slot].lower()
            rows = await self.repo.health_providers(spec.map.get(value, value))
            return [
                Place(
                    id=str(r["id"]),
                    name=r["name"],
                    kind="health",
                    detail=r["specialty"].title(),
                    distance_km=float(r["distance_km"]),
                    phone=r["phone"],
                    maps_url=r.get("maps_url"),
                    note=r.get("student_note"),
                )
                for r in rows
            ]
        return []

    @staticmethod
    def _helpline_contact(h: dict, domain: str) -> dict:
        """A helpline row shown as a contact card (still 100% from the database)."""
        return {
            "id": str(h["id"]),
            "name": h["name"],
            "role": "Helpline",
            "department": "National helpline" if h["scope"] == "national" else "Campus helpline",
            "domain": domain,
            "phone": h["number"],
            "hours": h["available"],
            "is_emergency": True,
        }

    # ================================================================ simple info (SRS 6.8)

    async def _info(
        self, state: ConversationState, history: list[Turn], text: str, topic: str, params: dict, domain: str | None = None
    ) -> ChatResponse:
        departments = await self.repo.departments()

        def ask(param: str) -> ChatResponse:
            state.pending_info = PendingInfo(topic=topic, params=params, asking=param)
            question = self.c.bot.info_questions[param]
            if param == "department":
                chips = [qr(d["name"], d["code"]) for d in departments]
            else:
                chips = [qr(f"Year {i}", str(i)) for i in range(1, 5)]
            return ChatResponse(reply_type="followup", text=question, domain="academics", quick_replies=chips)

        info_topic = self.tax.info_topics.get(topic)
        if topic == "exam_date" and params.get("department"):
            topic, info_topic = "exam_timetable", self.tax.info_topics.get("exam_timetable")

        if info_topic and info_topic.key_date_type:
            rows = await self.repo.key_dates(info_topic.key_date_type, self.today)
            if rows:
                return ChatResponse(reply_type="info", text=info.format_key_dates(rows), domain=domain)

        elif topic == "exam_timetable":
            dept, year, sem = params.get("department"), params.get("year"), params.get("semester")
            if await self.repo.exam_schedule_groups() > 1:
                if not dept:
                    return ask("department")
                if not (year or sem):
                    return ask("year")
            rows = await self.repo.exam_schedule(dept, int(year) if year else None, int(sem) if sem else None, self.today)
            if rows:
                return ChatResponse(reply_type="info", text=info.format_exams(rows), domain="academics")

        elif topic == "class_timetable":
            dept, year = params.get("department"), params.get("year")
            if not dept:
                return ask("department")
            if not year:
                return ask("year")
            day = params.get("day") or info.next_teaching_day(self.today, await self.repo.timetable_days(dept, int(year)))
            rows = await self.repo.timetable(dept, int(year), params.get("division"), day)
            if rows:
                name = next((d["name"] for d in departments if d["code"] == dept), dept)
                text_out = info.format_timetable(rows, name, year, params.get("division"), day)
                return ChatResponse(reply_type="info", text=text_out, domain="academics")

        elif topic == "office_hours" and params.get("office"):
            rows = await self.repo.contacts_by_office(params["office"])
            if rows:
                return ChatResponse(reply_type="info", text=info.format_office_hours(rows[0]), domain=rows[0]["domain"])

        # "policy" questions, or a table had nothing: try the knowledge base (RAG).
        docs = await self._kb(text, domain if domain in self.tax.domains else None)
        if docs:
            facts = "Knowledge base extracts:\n" + "\n".join(f"[{d.metadata['source_title']}] {d.page_content}" for d in docs)
            facts += "\nAnswer the question in 1 or 2 sentences using only these extracts."
            reply = await self._write(text, history, facts, domain, [], [], [])
            return ChatResponse(reply_type="info", text=reply, domain=domain)
        return await self._helpdesk_fallback(self.msg.not_sure)

    # ================================================================ crisis (SRS 6.7)

    async def _helplines(self) -> list[Helpline]:
        try:
            return [Helpline.model_validate(r) for r in await self.repo.helplines("crisis")]
        except Exception:
            log.exception("helplines lookup failed, using the list in safety.toml")
            return []

    def _safety_chips(self) -> list[QuickReply]:
        return [chip_qr(self.chips.safe), chip_qr(self.chips.not_safe)]

    async def _crisis(self, state: ConversationState, text: str) -> ChatResponse:
        state.reset_flow()
        state.crisis_active = True
        return ChatResponse(
            reply_type="crisis",
            text=text,
            domain="mental_wellbeing",
            quick_replies=self._safety_chips(),
            crisis=crisis.crisis_card(self.c, await self._helplines()),
        )

    async def _concern(self, state: ConversationState) -> ChatResponse:
        """FR-14: care, counselling contacts, and a gentle 'are you safe?'."""
        state.concern_shown = True
        state.awaiting_safety = True
        contacts = await self.repo.contacts_by_ids(self.flows.wellbeing_contacts.concern)
        return ChatResponse(
            reply_type="answer",
            text=self.c.bot.crisis.concern,
            domain="mental_wellbeing",
            quick_replies=self._safety_chips(),
            contacts=[Contact.model_validate(c) for c in contacts],
            crisis=crisis.crisis_card(self.c, await self._helplines()),
        )

    async def _after_safe(self, state: ConversationState) -> ChatResponse:
        state.crisis_active = False
        state.awaiting_safety = False
        state.reset_flow()
        contacts = await self.repo.contacts_by_ids(self.flows.wellbeing_contacts.after_safe)
        return ChatResponse(
            reply_type="answer",
            text=self.msg.safe,
            domain="mental_wellbeing",
            quick_replies=self.domain_chips(),
            contacts=[Contact.model_validate(c) for c in contacts],
        )

    async def _safety(self, text: str, history: list[Turn]) -> str:
        """The caller can use a fixed supportive reply when screening is unavailable."""
        try:
            return await self.llm.safety(text, history)
        except Exception as exc:
            log.warning("Safety check unavailable (%s)", type(exc).__name__)
            return "unavailable"

    # ================================================================ helpers

    def domain_chips(self) -> list[QuickReply]:
        return [qr(d.label, k) for k, d in self.tax.chip_domains.items()]

    def closing_chips(self) -> list[QuickReply]:
        return [chip_qr(self.chips.that_helped), chip_qr(self.chips.something_else), chip_qr(self.chips.start_over)]

    def after_chips(self) -> list[QuickReply]:
        return [chip_qr(self.chips.something_else), chip_qr(self.chips.start_over)]

    def offer_chip(self, domain: str) -> QuickReply:
        phrase = self.tax.domains[domain].offer
        return qr(self.chips.offer_second.label.format(phrase=phrase), self.chips.offer_second.value)

    def domain_from_text(self, text: str) -> str | None:
        t = normalize(text)
        for k, d in self.tax.chip_domains.items():
            if t and t in (normalize(k), normalize(d.label)):
                return k
        return None

    def sub_from_text(self, domain: str, text: str) -> str | None:
        t = normalize(text)
        for sub, sc in self.tax.domains[domain].sub_categories.items():
            if t in (normalize(sub), normalize(sc.label)):
                return sub
        return None

    async def _helpdesk_fallback(self, text: str) -> ChatResponse:
        rules = await self.repo.rules_for(*split_key(self.flows.helpdesk))
        ids, _ = select(rules, {}, 0, self.flows.max_contacts)
        desk = await self.repo.contacts_by_ids(ids)
        return ChatResponse(
            reply_type="fallback",
            text=text,
            domain="general",
            quick_replies=self.after_chips(),
            contacts=[Contact.model_validate(c) for c in desk],
        )

    async def _kb(self, query: str, domain: str | None) -> list:
        if self.embeddings is None:
            return []
        try:
            retriever = KBRetriever(
                repo=self.repo,
                embeddings=self.embeddings,
                domain=domain,
                k=self.flows.kb_results,
                max_distance=self.s.kb_max_distance,
            )
            # LangChain: retrievers are Runnables, so .ainvoke(query) -> list[Document]
            return await retriever.ainvoke(query)
        except Exception:
            log.warning("KB search failed", exc_info=True)
            return []

    def _facts(self, state, contacts, notes, schemes, places, kb_docs, escalated: bool, rules) -> str:
        """Everything the reply LLM may talk about. No phone numbers or emails in here."""
        d = self.tax.domains.get(state.domain)
        sub_label = d.sub_categories[state.sub_category].label if d and state.sub_category in d.sub_categories else state.sub_category
        lines = [f"Topic: {d.label if d else state.domain} - {sub_label}"]
        if state.filled_slots:
            lines.append("What the student told us: " + ", ".join(f"{k} = {v}" for k, v in state.filled_slots.items()))
        if escalated:
            lines.append("The student says the earlier contact did not help, so these are the next level up.")
            if state.escalation_step >= max_step(rules):
                lines.append(self.msg.escalation_top)
        lines.append("Contacts shown as cards (refer to them by name and role):")
        for c in contacts:
            extra = f" Hours: {c['hours']}." if c.get("hours") else ""
            bring = f" Mention or bring: {c['what_to_bring']}." if c.get("what_to_bring") else ""
            lines.append(f"- {c['name']}, {c['role']}, {c['department']}.{extra}{bring}")
        if notes:
            lines.append("Notes: " + " ".join(n.rstrip(".") + "." for n in notes))
        if schemes:
            lines.append("Scheme results (shown as cards):")
            lines += [f"- {s.scheme.name}: {s.status.replace('_', ' ')}. {s.scheme.benefit}. {s.reason}" for s in schemes]
        elif key(state.domain, state.sub_category) == self.flows.schemes.sub_category:
            lines.append("No scheme matched the student's answers; the contacts shown can advise.")
        if places:
            lines.append(f"{len(places)} nearby places are shown as cards with Maps links.")
        if kb_docs:
            lines.append("Knowledge base extracts:")
            lines += [f"[{doc.metadata['source_title']}] {doc.page_content}" for doc in kb_docs]
        return "\n".join(lines)

    async def _write(self, text, history, facts, domain, contacts, schemes, places) -> str:
        """Reply LLM, with a template fallback so an answer never fails because of the LLM."""
        try:
            raw = await self.llm.reply(text, history, facts, domain)
            reply = sanitize_reply(raw)
            if reply and not contains_contact_details(reply):
                return reply
        except Exception:
            log.warning("reply LLM failed, using template", exc_info=True)
        return self._template(domain, contacts, schemes, places)

    def _template(self, domain, contacts, schemes, places) -> str:
        d = self.tax.domains.get(domain)
        parts = [d.ack if d else self.tax.domains["general"].ack]
        if contacts:
            c = contacts[0]
            parts.append(self.msg.fallback_answer.format(name=c["name"], role=c["role"], department=c["department"]))
            if c.get("what_to_bring"):
                parts.append(self.msg.fallback_bring.format(what=c["what_to_bring"].rstrip(".")))
        if schemes:
            parts.append(self.msg.fallback_schemes.format(scheme=schemes[0].scheme.name))
        if places:
            parts.append(self.msg.fallback_places.format(count=len(places)))
        return " ".join(parts)
