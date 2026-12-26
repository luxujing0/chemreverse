"""Offline contracts for provider selection, redaction, fallback and request budgets."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.services.llm_client import CallBudget, LLMClient

GEMINI = {"api_key": "mock-gemini-secret", "model": "gemini-test"}
COMPAT = {
    "openai_api_key": "mock-compat-secret",
    "openai_base_url": "https://provider.example/v1/",
    "openai_model": "example/model",
}
RULE = ("教学底稿", "pedagogical_rule_engine")
FALLBACK = ("教学底稿", "pedagogical_rule_engine_fallback")


def make_client(**options):
    defaults = dict(api_key="", model="gemini-test", openai_api_key="", openai_base_url="", openai_model="")
    return LLMClient(**{**defaults, **options})


def ask(client):
    return client.generate("导师规则", "怎么判断?", RULE[0], rate_key="student:1")


@pytest.fixture
def upstream(monkeypatch):
    """Intercept every LLM request, including accidental additional requests."""
    requests, replies = [], []

    def post(self, url, *, json, headers):
        request = httpx.Request("POST", url, json=json, headers=headers)
        requests.append(request)
        if not replies:
            pytest.fail("Unexpected external model call")
        result = replies.pop(0)
        if isinstance(result, Exception):
            raise result
        status, data = result
        return httpx.Response(status, json=data, request=request)

    monkeypatch.setattr(httpx.Client, "post", post)
    return requests, replies


@pytest.mark.parametrize("settings,provider", [
    ({}, "pedagogical_rule_engine"),
    (GEMINI, "gemini"),
    (COMPAT, "openai_compatible"),
    ({**GEMINI, **COMPAT}, "gemini"),
    ({"openai_api_key": COMPAT["openai_api_key"]}, "pedagogical_rule_engine"),
])
def test_health_reports_configuration_without_probing_or_leaking(monkeypatch, upstream, settings, provider):
    monkeypatch.setattr(main, "llm_client", make_client(**settings))
    response = TestClient(main.app).get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["llm_provider"] == provider
    assert data["llm_configured"] is (provider != "pedagogical_rule_engine")
    assert data["gemini_configured"] is (provider == "gemini")
    assert "gemini_model" in data
    assert upstream[0] == []
    assert not any(value in response.text for value in ("provider.example", "mock-gemini-secret", "mock-compat-secret"))


def test_no_implicit_third_party_endpoint_or_missing_key(upstream):
    assert ask(make_client()) == RULE
    assert ask(make_client(**{**GEMINI, "model": ""})) == RULE
    assert ask(make_client(**{**COMPAT, "openai_model": ""})) == RULE
    assert ask(make_client(**{**COMPAT, "openai_base_url": ""})) == RULE
    assert upstream[0] == []


@pytest.mark.parametrize("url", [
    "http://provider.example/v1",
    "https://name:pass@provider.example/v1",
    "https://provider.example/v1?key=test",
    "https://provider.example/v1#fragment",
    "not-a-url",
])
def test_unsafe_compat_url_never_receives_the_key(upstream, url):
    assert ask(make_client(**{**COMPAT, "openai_base_url": url})) == RULE
    assert upstream[0] == []


def test_gemini_request_uses_header_and_skips_thought_parts(upstream):
    requests, replies = upstream
    replies.append((200, {"candidates": [{"content": {"parts": [
        {"text": "hidden", "thought": True}, {"text": "先看"}, {"text": "积分。"},
    ]}}]}))
    assert ask(make_client(**GEMINI, **COMPAT)) == ("先看积分。", "gemini-test")
    request, = requests
    assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent"
    assert request.headers["x-goog-api-key"] == GEMINI["api_key"]
    assert "authorization" not in request.headers
    body = json.loads(request.content)
    assert body["system_instruction"]["parts"][0]["text"] == "导师规则"
    assert body["contents"][0]["parts"][0]["text"] == "怎么判断?"


def test_compat_request_and_gemini_failover(upstream):
    requests, replies = upstream
    replies.extend([(503, {"error": "provider unavailable"}), (200, {"choices": [
        {"message": {"content": " 看裂分。 "}}
    ]})])
    assert ask(make_client(**GEMINI, **COMPAT)) == ("看裂分。", COMPAT["openai_model"])
    first, second = requests
    assert first.url.host == "generativelanguage.googleapis.com"
    assert str(second.url) == "https://provider.example/v1/chat/completions"
    assert second.headers["authorization"] == "Bearer " + COMPAT["openai_api_key"]
    assert "x-goog-api-key" not in second.headers
    body = json.loads(second.content)
    assert body["model"] == COMPAT["openai_model"]
    assert body["messages"] == [
        {"role": "system", "content": "导师规则"}, {"role": "user", "content": "怎么判断?"},
    ]


@pytest.mark.parametrize("options,reply", [
    (GEMINI, httpx.ReadTimeout("mock-gemini-secret")),
    (GEMINI, (200, {"candidates": [{"content": {"parts": []}}]})),
    (COMPAT, (401, {"error": "mock-compat-secret"})),
    (COMPAT, (200, {"choices": [{"message": {"content": None}}]})),
    (COMPAT, (200, {"choices": []})),
])
def test_upstream_failure_falls_back_without_disclosing_errors(upstream, options, reply, caplog):
    upstream[1].append(reply)
    assert ask(make_client(**options)) == FALLBACK
    assert len(upstream[0]) == 1
    assert "mock-compat-secret" not in caplog.text
    assert "mock-gemini-secret" not in caplog.text


def test_each_provider_attempt_consumes_budget(upstream):
    client = make_client(**GEMINI, **COMPAT)
    client.budget = CallBudget(1, 10, 100)
    upstream[1].append((503, {}))
    assert ask(client) == (RULE[0], "pedagogical_rule_engine_rate_limited")
    assert len(upstream[0]) == 1


def test_long_compatible_model_id_only_shortens_the_stored_label(upstream):
    model = "provider/" + "m" * 80
    upstream[1].append((200, {"choices": [{"message": {"content": "实验谱"}}]}))
    text, label = ask(make_client(**{**COMPAT, "openai_model": model}))
    assert text == "实验谱" and model.startswith(label)
    assert len(label + "+spoiler_guard") <= 64
    assert json.loads(upstream[0][0].content)["model"] == model


def test_model_and_url_config_cannot_expose_a_credential(monkeypatch, upstream):
    client = make_client(**{
        **GEMINI, **COMPAT,
        "model": COMPAT["openai_api_key"],
        "openai_base_url": "https://provider.example/" + GEMINI["api_key"],
    })
    monkeypatch.setattr(main, "llm_client", client)
    assert ask(client) == RULE
    response = TestClient(main.app).get("/api/health")
    assert response.json()["llm_provider"] == RULE[1]
    assert COMPAT["openai_api_key"] not in response.text
    assert GEMINI["api_key"] not in response.text
    assert upstream[0] == []


@pytest.mark.parametrize("options", [GEMINI, COMPAT])
def test_do_not_store_provider_responses_that_echo_keys(upstream, options):
    secret = options.get("api_key") or options["openai_api_key"]
    body = {
        "choices": [{"message": {"content": "Bearer " + secret}}],
        "candidates": [{"content": {"parts": [{"text": "API key: " + secret}]}}],
    }
    upstream[1].append((200, body))
    assert ask(make_client(**options)) == FALLBACK
