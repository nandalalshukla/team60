"""LLM wiring, checked offline (building a chain makes no network call)."""

import json

import pytest

from app.core.config import BACKEND_DIR, Settings
from app.core.content import load_content
from app.core.llm import LLMNotConfigured, LLMServices, parse_spec
from app.pipeline.router import RouterOutput, strict_router_model

C = load_content(str(BACKEND_DIR / "content"))


def services(**kw) -> LLMServices:
    return LLMServices(Settings(_env_file=None, **{"google_api_key": "dummy", **kw}), C)


@pytest.mark.parametrize("project_key", ["project-key", ""])
def test_google_key_prefers_nonempty_project_key(tmp_path, monkeypatch, project_key):
    env_file = tmp_path / ".env"
    env_file.write_text(f"GOOGLE_API_KEY={project_key}\nDATABASE_URL=file-db\n", encoding="utf-8")
    monkeypatch.setenv("GOOGLE_API_KEY", "windows-key")
    monkeypatch.setenv("DATABASE_URL", "env-db")

    settings = Settings(_env_file=env_file)

    assert settings.google_api_key == (project_key or "windows-key")
    assert settings.database_url == "env-db"
    assert Settings(_env_file=None).google_api_key == "windows-key"
    assert Settings(_env_file=env_file, google_api_key="explicit-key").google_api_key == "explicit-key"


def test_needs_google_key():
    llm = services(google_api_key="")
    assert not llm.configured and llm.key_name == "GOOGLE_API_KEY"
    with pytest.raises(LLMNotConfigured):
        llm._build("router", "gemini-x", lambda m: m)


def test_model_spec_parsing():
    assert parse_spec("gemini-3.7-flash:low") == ("gemini-3.7-flash", "low")
    assert parse_spec("gemini-3.5-flash-lite") == ("gemini-3.5-flash-lite", None)
    assert parse_spec("gemma-4-31b-it:none") == ("gemma-4-31b-it", None)


def test_each_job_falls_back_to_other_models():
    llm = services(router_model="a:minimal", fallback_models="a:low,b:minimal,c:low")
    assert llm.models_for(llm.s.router_model) == ["a:minimal", "b:minimal", "c:low"]  # 'a' not repeated
    chain = llm._build("router", llm.s.router_model, lambda m: m)  # no network
    assert len(chain.fallbacks) == 2


def test_thinking_level_per_model_and_no_temperature():
    m = services()._gemini("gemini-3.7-flash:low")
    params = m._prepare_params(stop=None)
    assert params.thinking_config.thinking_level.value == "LOW"
    assert params.temperature is None
    assert services()._gemini("gemini-3.1-flash-lite:none").thinking_config is None


def test_router_schema_is_strict_and_has_no_open_dicts():
    schema = strict_router_model(C.taxonomy).model_json_schema()
    text = json.dumps(schema)
    assert '"additionalProperties": {' not in text  # Gemini can't fill free-form objects
    assert "hostel_complaint" in text and "medical_emergency" in text  # enum from taxonomy.toml


def test_router_output_is_lenient():
    a = RouterOutput(intent="need_support", filled_slots={"block": "C"}, confidence=7)
    b = RouterOutput(intent="need_support", filled_slots=[{"name": "block", "value": "C"}], escalate="true")
    assert a.slots() == b.slots() == {"block": "C"}
    assert a.confidence == 1.0 and b.escalate is True
