"""Offline tests for Agent Framework provider construction."""

from __future__ import annotations

import os
import runpy
import shutil
from pathlib import Path
from unittest.mock import Mock, patch

import agent_framework
import agent_framework.foundry
import agent_framework.openai
import httpx
import pytest
from azure.core.credentials import AccessToken
from azure.identity import DefaultAzureCredential

with patch("dotenv.load_dotenv"):
    from app.clients.agent_factory import _agent_from_client, _build_chat_client
    from app.config import Settings, get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setattr("app.clients.agent_factory.get_settings", lambda: Settings(_env_file=None))
    yield
    get_settings.cache_clear()


@pytest.fixture
def provider_settings(monkeypatch):
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.test/api/projects/project")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.test")
    monkeypatch.setenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
    monkeypatch.delenv("AZURE_OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")


def test_default_model_names(monkeypatch):
    for name in ("CHAT_MODEL", "ROUTER_MODEL", "REASONING_MODEL"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=None)

    assert settings.chat_model == "gemini-4-hydrogen"
    assert settings.router_model == "gemini-3.5-flash-lite"
    assert settings.reasoning_model == "gemini-4-carbon"


def test_foundry_client(monkeypatch, provider_settings):
    monkeypatch.setenv("MODEL_PROVIDER", "foundry")
    credential = DefaultAzureCredential()
    with (
        patch("azure.identity.DefaultAzureCredential", return_value=credential),
        patch.object(
            agent_framework.foundry,
            "FoundryChatClient",
            wraps=agent_framework.foundry.FoundryChatClient,
        ) as constructor,
    ):
        client = _build_chat_client("test-model")

    assert client is not None
    constructor.assert_called_once_with(
        project_endpoint="https://example.test/api/projects/project",
        model="test-model",
        credential=credential,
    )


@pytest.mark.parametrize("api_key", [None, "", "   ", "test-key"])
def test_azure_openai_client(monkeypatch, provider_settings, api_key):
    monkeypatch.setenv("MODEL_PROVIDER", "azure_openai")
    if api_key is not None:
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", api_key)
    with patch("dotenv.load_dotenv"):
        runpy.run_path(str(Path(__file__).resolve().parents[1] / "app" / "config.py"))
    credential = DefaultAzureCredential()
    with (
        patch("azure.identity.DefaultAzureCredential", return_value=credential) as credential_cls,
        patch.object(
            agent_framework.openai,
            "OpenAIChatCompletionClient",
            wraps=agent_framework.openai.OpenAIChatCompletionClient,
        ) as constructor,
    ):
        client = _build_chat_client("test-model")

    assert client is not None
    if api_key == "test-key":
        constructor.assert_called_once_with(
            azure_endpoint="https://example.test",
            api_version="2024-10-21",
            model="test-model",
            api_key="test-key",
        )
    else:
        constructor.assert_called_once_with(
            azure_endpoint="https://example.test",
            api_version="2024-10-21",
            model="test-model",
            credential=credential,
        )
    assert credential_cls.call_count == (1 if api_key != "test-key" else 0)
    assert os.environ.get("AZURE_OPENAI_API_KEY") == ("test-key" if api_key == "test-key" else None)


@pytest.mark.parametrize("api_key", ["", "   ", "test-key"])
def test_config_cleans_dotenv_key(monkeypatch, tmp_path, api_key):
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    shutil.copy(Path(__file__).resolve().parents[1] / "app" / "config.py", app_dir)
    (tmp_path / ".env").write_text(f'AZURE_OPENAI_API_KEY="{api_key}"\n')
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "placeholder")
    monkeypatch.delenv("AZURE_OPENAI_API_KEY")

    runpy.run_path(str(app_dir / "config.py"))

    assert os.environ.get("AZURE_OPENAI_API_KEY") == (api_key if api_key.strip() else None)


async def test_azure_credential_request(monkeypatch, provider_settings):
    monkeypatch.setenv("MODEL_PROVIDER", "azure_openai")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "")
    with patch("dotenv.load_dotenv"):
        runpy.run_path(str(Path(__file__).resolve().parents[1] / "app" / "config.py"))
    class TestCredential:
        def get_token(self, *scopes, **kwargs):
            return AccessToken("test-token", 4102444800)

    credential = TestCredential()
    requests = []

    async def respond(self, request, **kwargs):
        requests.append(request)
        return httpx.Response(
            200, json={"id": "test", "choices": [], "created": 0, "model": "test"},
            request=request,
        )

    with (
        patch("azure.identity.DefaultAzureCredential", return_value=credential),
        patch.object(httpx.AsyncClient, "send", respond),
    ):
        client = _build_chat_client("test-model")
        await client.client.chat.completions.create(model="test-model", messages=[])

    expected_auth = "Bearer " + credential.get_token().token
    assert requests[0].headers["authorization"] == expected_auth
    assert "api-key" not in requests[0].headers
    assert requests[0].url.path == "/openai/deployments/test-model/chat/completions"
    assert requests[0].url.params["api-version"] == "2024-10-21"


def test_openai_client(monkeypatch, provider_settings):
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    with patch.object(
        agent_framework.openai,
        "OpenAIChatClient",
        wraps=agent_framework.openai.OpenAIChatClient,
    ) as constructor:
        client = _build_chat_client("test-model")

    assert client is not None
    constructor.assert_called_once_with(api_key="test-key", model="test-model")


def test_gemini_client(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "gemini")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    with patch.object(
        agent_framework.openai,
        "OpenAIChatCompletionClient",
        wraps=agent_framework.openai.OpenAIChatCompletionClient,
    ) as constructor:
        client = _build_chat_client("test-model")

    assert client is not None
    constructor.assert_called_once_with(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key="test-google-key",
        model="test-model",
    )


@pytest.mark.parametrize("api_key", [None, "", "   "])
def test_gemini_client_requires_api_key(monkeypatch, api_key):
    monkeypatch.setenv("MODEL_PROVIDER", "gemini")
    if api_key is None:
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GOOGLE_API_KEY", api_key)

    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        _build_chat_client("test-model")


def test_agent_fallback():
    client = agent_framework.openai.OpenAIChatClient(api_key="test-key", model="test-model")
    client.as_agent = None
    with patch.object(agent_framework, "Agent", wraps=agent_framework.Agent) as constructor:
        agent = _agent_from_client(client, "test-agent", "test instructions", [])

    assert agent is not None
    constructor.assert_called_once_with(
        client=client, name="test-agent", instructions="test instructions"
    )


def test_agent_factory_method():
    client = Mock()
    tool = object()

    agent = _agent_from_client(client, "test-agent", "test instructions", [tool])

    client.as_agent.assert_called_once_with(
        name="test-agent", instructions="test instructions", tools=[tool]
    )
    assert agent is client.as_agent.return_value
