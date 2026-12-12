"""Shared test fixtures.

Integration tests run against a REAL Postgres (TEST_DATABASE_URL, e.g. a Neon
branch called "test"). The schema is dropped and recreated, so never point it
at the main database. The LLM is replaced by FakeLLM so tests check our logic
deterministically; tests/eval/ runs the real LLM.
"""

import asyncio
from datetime import date
from pathlib import Path

import psycopg
import pytest

from app.core.config import Settings
from app.core.content import Content, load_content
from app.db.pool import make_pool
from app.db.repo import Repo
from app.pipeline.orchestrator import Pipeline
from app.pipeline.router import RouterOutput

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "db" / "schema.sql"
FIXTURES = ROOT / "tests" / "fixtures" / "test_data.sql"
TODAY = date(2026, 12, 12)


def _settings() -> Settings:
    return Settings()


def pytest_asyncio_loop_factories(config, item):
    # psycopg async needs a selector loop; Windows defaults to Proactor.
    return {"selector": asyncio.SelectorEventLoop}


def pytest_collection_modifyitems(config, items):
    if _settings().test_database_url:
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL not set (create a Neon 'test' branch)")
    for item in items:
        if "db" in item.keywords:
            item.add_marker(skip)


def reset_test_db(url: str) -> None:
    """Drop + recreate every table, then load the fixture rows."""
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
        conn.execute(FIXTURES.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    s = _settings()
    assert s.test_database_url, "TEST_DATABASE_URL missing"
    assert s.test_database_url != s.database_url, "Refusing to wipe the main database: use a separate test branch"
    return s.model_copy(update={"database_url": s.test_database_url, "demo_mode": "off"})


@pytest.fixture(scope="session")
async def repo(test_settings):
    reset_test_db(test_settings.test_database_url)
    pool = make_pool(test_settings.test_database_url)
    await pool.open()
    yield Repo(pool)
    await pool.close()


class FakeLLM:
    """Stands in for LLMServices. Tests script what the 'LLM' answers.

    routes: message -> RouterOutput      safety: message -> level
    """

    configured = True

    def __init__(self):
        self.routes: dict[str, RouterOutput | None] = {}
        self.safety_levels: dict[str, str] = {}
        self.reply_text = "Here is who can help. You can call them on +91 20 4000 9999 today."
        self.fail_reply = False
        self.fail_route = False
        self.route_calls = 0
        self.safety_calls = 0

    def route_to(self, message: str, **kw) -> None:
        self.routes[message] = RouterOutput(**{"confidence": 0.9, **kw})

    async def safety(self, message, history):
        self.safety_calls += 1
        return self.safety_levels.get(message, "none")

    async def route(self, message, history, inputs):
        self.route_calls += 1
        if self.fail_route:
            raise RuntimeError("simulated LLM outage")
        if message not in self.routes:
            raise AssertionError(f"FakeLLM: no scripted route for {message!r}")
        return self.routes[message]

    async def reply(self, message, history, facts, domain):
        if self.fail_reply:
            raise RuntimeError("simulated reply failure")
        self.last_facts = facts
        return self.reply_text

    async def ping(self):
        return True


@pytest.fixture(scope="session")
def content() -> Content:
    return load_content(_settings().content_dir)


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def pipeline(repo, fake_llm, test_settings, content) -> Pipeline:
    return Pipeline(repo, fake_llm, test_settings, content, embeddings=None, today=TODAY)
