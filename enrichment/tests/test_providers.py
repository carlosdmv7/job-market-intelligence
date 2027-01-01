"""Provider tests: JSON extraction + Ollama parsing (mocked httpx)."""

from __future__ import annotations

import json

import httpx
import pytest

from jmi_core.schema import VisaSponsorshipStatus
from jmi_core.settings import Settings
from jmi_enrichment.models import LLMJobClassification
from jmi_enrichment.providers import (
    AnthropicProvider,
    ClassificationError,
    GeminiProvider,
    OllamaProvider,
    extract_json,
    get_provider,
)

VALID_JSON = json.dumps(
    {
        "normalized_role": "Data Engineer",
        "role_family": "Data Engineering",
        "seniority": "mid",
        "employment_type": "full_time",
        "remote_policy": "remote",
        "technologies": ["dbt", "snowflake"],
        "visa": {
            "status": "explicit_yes",
            "confidence": 0.9,
            "evidence": "we sponsor",
            "reasoning": None,
        },
        "requires_local_language": False,
        "working_languages": ["en"],
        "english_sufficient": True,
        "relocation_support": True,
        "enrichment_confidence": 0.88,
    }
)


def test_extract_json_plain_and_fenced():
    assert extract_json('{"a": 1}') == '{"a": 1}'
    assert extract_json('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert extract_json('Here you go: {"a": 1} done') == '{"a": 1}'
    assert extract_json('{"a": [{"b": 1}]}\n]}]}') == '{"a": [{"b": 1}]}'
    with pytest.raises(ClassificationError):
        extract_json("no json here")


def test_ollama_provider_parses(monkeypatch):
    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "message": {"content": VALID_JSON},
                "prompt_eval_count": 250,
                "eval_count": 90,
            }

    captured = {}

    def fake_post(url, json=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        return FakeResp()

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OllamaProvider("qwen2.5:7b")
    result, usage = provider.classify(system="sys", user="usr", schema=LLMJobClassification)

    assert result.visa.status is VisaSponsorshipStatus.EXPLICIT_YES
    assert result.technologies == ["dbt", "snowflake"]
    assert usage.input_tokens == 250
    assert usage.output_tokens == 90
    assert usage.cost_usd == 0.0
    assert captured["url"].endswith("/api/chat")
    assert captured["json"]["format"] == "json"


def test_ollama_provider_raises_on_bad_json(monkeypatch):
    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"message": {"content": "not json"}}

    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResp())
    with pytest.raises(ClassificationError):
        OllamaProvider("m").classify(system="s", user="u", schema=LLMJobClassification)


def test_default_provider_is_gemini():
    """The default has to be a provider that runs where this code runs.

    Pinned because it silently wasn't: the default said `ollama` while the
    pipeline, CI and the deployed app all overrode it, and the one surface that
    didn't (the app's live-configuration caption) advertised a provider it could
    not reach. `_env_file=None` so a developer's own .env cannot mask a
    regression here. See ADR 0008.
    """
    defaults = Settings(_env_file=None)
    assert defaults.llm_provider == "gemini"
    assert defaults.llm_model.startswith("gemini-")


def test_get_provider_selection():
    assert isinstance(get_provider(Settings(llm_provider="ollama")), OllamaProvider)
    assert isinstance(
        get_provider(Settings(llm_provider="gemini", gemini_api_key="k")), GeminiProvider
    )
    assert isinstance(get_provider(Settings(llm_provider="anthropic")), AnthropicProvider)
    with pytest.raises(ValueError):
        get_provider(Settings(llm_provider="bogus"))


def test_gemini_requires_key():
    with pytest.raises(ClassificationError):
        GeminiProvider("gemini-2.0-flash", api_key=None)


def test_provider_errors_never_leak_the_api_key():
    """Gemini authenticates via a query parameter, so httpx's own error string
    contains the key — and the Streamlit app prints provider errors verbatim on
    a public page. Every provider error must be scrubbed first."""
    from jmi_enrichment.providers import redact

    raw = (
        "Client error '429 Too Many Requests' for url "
        "'https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.5-flash-lite:generateContent?key=AQ.Ab8RN6JgKQB4qx7_secret'"
    )
    cleaned = redact(raw)
    assert "AQ.Ab8RN6JgKQB4qx7_secret" not in cleaned
    assert "key=[REDACTED]" in cleaned
    assert "429 Too Many Requests" in cleaned  # the useful part survives

    # Other credential-ish parameter names, and multi-param URLs.
    assert redact("https://x/y?a=1&api_key=abc123&b=2") == (
        "https://x/y?a=1&api_key=[REDACTED]&b=2"
    )
    assert redact("nothing sensitive here") == "nothing sensitive here"


def test_the_gemini_key_is_not_in_the_url(monkeypatch):
    """httpx quotes the URL in every error, and errors reach logs and the public app."""
    import httpx

    sent = {}

    def post(url, **kwargs):
        sent.update(kwargs, url=url)
        raise httpx.ConnectError("boom")

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ClassificationError):
        GeminiProvider("m", api_key="SECRET").complete(system="s", user="u")
    assert sent["headers"] == {"x-goog-api-key": "SECRET"}
    assert "params" not in sent
    assert "SECRET" not in sent["url"]
