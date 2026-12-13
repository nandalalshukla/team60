from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.pipeline.orchestrator import Pipeline
from app.pipeline.router import RouterOutput
from app.pipeline.state import ConversationState, LastAnswer


@pytest.mark.asyncio
async def test_identity_questions_are_answered_without_resetting_support_state(content):
    pipeline = Pipeline(None, None, Settings(_env_file=None), content)
    state = ConversationState(domain="academics", sub_category="attendance", pending_slot="dept")
    before = state.model_dump()

    intro = await pipeline.process(state, [], "Who are you? And what can you do?", "academics")
    assert intro.reply_type == "info"
    assert "Quill" in intro.text and "assignment deadlines" in intro.text
    assert state.model_dump() == before
    assert not intro.contacts

    general = await pipeline.process(ConversationState(), [], "Who are you?", None)
    assert "Sahay" in general.text and "dictate" in general.text
    assert len(general.quick_replies) == 5


@pytest.mark.asyncio
async def test_identity_request_does_not_interrupt_an_active_safety_check(content):
    repo = SimpleNamespace(helplines=AsyncMock(return_value=[]))
    llm = SimpleNamespace(safety=AsyncMock(return_value="none"))
    pipeline = Pipeline(repo, llm, Settings(_env_file=None), content)
    state = ConversationState(crisis_active=True)

    reply = await pipeline.process(state, [], "Who are you?", "mental_wellbeing")
    assert reply.reply_type == "crisis"
    assert state.crisis_active


@pytest.mark.asyncio
async def test_coursework_deadline_asks_for_timing_and_prepares_a_reviewable_message(content):
    pipeline = Pipeline(None, None, Settings(_env_file=None), content)
    state = ConversationState()

    question = await pipeline.process(state, [], "An assignment deadline", "academics")
    assert question.reply_type == "followup"
    assert state.coursework_deadline == "waiting"

    plan = await pipeline.process(state, [], "deadline_passed", "academics")
    assert "instructor" in plan.text and "what options" in plan.text
    assert any(chip.value == "prepare_message" for chip in plan.quick_replies)

    draft = await pipeline.process(state, [], "Help me draft a message", "academics")
    assert draft.reply_type == "info"
    assert "missed the deadline" in draft.draft and "[proposed date]" in draft.draft


@pytest.mark.asyncio
@pytest.mark.parametrize("level", ["none", "unavailable"])
async def test_wellbeing_conversation_uses_safety_check_and_offers_human_support(content, level):
    repo = SimpleNamespace(slot_catalog=AsyncMock(return_value=[]), departments=AsyncMock(return_value=[]))
    llm = SimpleNamespace(
        route=AsyncMock(return_value=RouterOutput(intent="wellbeing_chat", domain="mental_wellbeing", confidence=0.9)),
        safety=AsyncMock(return_value=level),
        wellbeing=AsyncMock(return_value="Moving away can feel lonely. What has been the hardest part of the change for you?"),
    )
    pipeline = Pipeline(repo, llm, Settings(_env_file=None), content)
    state = ConversationState()
    message = "I feel lonely since moving away. I just want to talk."
    result = await pipeline.process(state, [], message, None)

    assert result.domain == "mental_wellbeing" and result.reply_type == "followup"
    assert any(chip.value == "talk_to_counsellor" for chip in result.quick_replies)
    llm.safety.assert_awaited_once_with(message, [])
    if level == "none":
        assert "Moving away can feel lonely" in result.text
        llm.wellbeing.assert_awaited_once_with(message, [])
    else:
        llm.wellbeing.assert_not_awaited()


@pytest.mark.asyncio
async def test_unresolved_issue_can_escalate_without_reclassifying_the_conversation(content):
    repo = SimpleNamespace(rules_for=AsyncMock(return_value=[SimpleNamespace(escalation_level=1), SimpleNamespace(escalation_level=2)]))
    pipeline = Pipeline(repo, None, Settings(_env_file=None), content)
    pipeline._answer = AsyncMock(return_value=SimpleNamespace(reply_type="answer"))
    state = ConversationState(last_answer=LastAnswer(domain="academics", sub_category="faculty_issue", filled_slots={"dept": "comp"}))

    reply = await pipeline.process(state, [], "still_unresolved", "academics")
    assert reply.reply_type == "answer"
    assert state.escalation_step == 1 and state.filled_slots == {"dept": "comp"}
    assert pipeline._answer.await_args.kwargs["escalated"] is True
