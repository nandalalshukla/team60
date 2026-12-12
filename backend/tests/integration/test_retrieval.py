"""RAG with real fastembed embeddings + pgvector (downloads ~70 MB model once)."""

from uuid import uuid4

import pytest

from app.pipeline.orchestrator import Pipeline
from app.pipeline.retrieval import FastEmbedEmbeddings, KBRetriever

pytestmark = pytest.mark.db

CHUNKS = [
    ("academics", "Medical leave policy", "Students who miss an exam due to illness must submit a medical certificate from the Campus Health Centre to the Exam Cell within 7 days to apply for a re-exam."),
    ("accommodation", "Hostel rules", "Hostel gates close at 10 pm. Guests are not allowed in rooms after 8 pm. Cooking appliances are not permitted."),
    ("finance", "Fee policy", "The caution deposit is refunded within 30 days after the student leaves the hostel and returns the room key."),
]


@pytest.fixture(scope="module")
def embeddings(test_settings):
    return FastEmbedEmbeddings(test_settings.embedding_model, test_settings.embedding_cache_dir)


@pytest.fixture(scope="module")
async def seeded_kb(repo, embeddings):
    # This is what the data person's seed script does: passage-embed each chunk.
    vectors = embeddings.embed_documents([c[2] for c in CHUNKS])
    assert len(vectors[0]) == 384
    await repo._all("DELETE FROM kb_chunks RETURNING id")
    for i, ((domain, title, content), vec) in enumerate(zip(CHUNKS, vectors, strict=True)):
        await repo._all(
            """INSERT INTO kb_chunks (domain, source_title, source_file, chunk_index, content, embedding)
               VALUES (%s, %s, %s, 0, %s, %s::vector) RETURNING id""",
            (domain, title, f"test_{i}.md", content, "[" + ",".join(map(str, vec)) + "]"),
        )
    yield
    await repo._all("DELETE FROM kb_chunks RETURNING id")


async def test_retriever_finds_relevant_chunk(repo, embeddings, seeded_kb):
    retriever = KBRetriever(repo=repo, embeddings=embeddings, max_distance=1.0)
    docs = await retriever.ainvoke("what time do hostel gates close at night?")
    assert docs[0].metadata["source_title"] == "Hostel rules"
    print("distances:", [round(d.metadata["distance"], 3) for d in docs])


async def test_retriever_domain_filter_and_threshold(repo, embeddings, seeded_kb, test_settings):
    retriever = KBRetriever(repo=repo, embeddings=embeddings, domain="finance", max_distance=test_settings.kb_max_distance)
    docs = await retriever.ainvoke("when do I get my caution deposit back?")
    assert [d.metadata["source_title"] for d in docs] == ["Fee policy"]
    # An unrelated question finds nothing under the threshold -> bot says "not sure" (FR-45).
    assert await retriever.ainvoke("who won the cricket world cup?") == []


async def test_policy_question_answered_from_kb(repo, embeddings, seeded_kb, fake_llm, test_settings, content):
    p = Pipeline(repo, fake_llm, test_settings, content, embeddings=embeddings)
    fake_llm.reply_text = "You need a medical certificate from the Health Centre within 7 days."
    fake_llm.route_to("what do I need for a re-exam after being sick?", intent="simple_info", domain="academics", info_topic="policy")
    r = await p.handle(uuid4(), "what do I need for a re-exam after being sick?")
    assert r.reply_type == "info" and "7 days" in r.text
    assert "Medical leave policy" in fake_llm.last_facts
