"""Offline tests for Agent Framework provider construction."""

from __future__ import annotations

from unittest.mock import Mock, patch

import agent_framework
import agent_framework.foundry
import agent_framework.openai
import pytest
from azure.identity import DefaultAzureCredential

from app.clients.agent_factory import _agent_from_client, _build_chat_client
from app.config import get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def provider_settings(monkeypatch):
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.test/api/projects/project")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.test")
    monkeypatch.setenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
    monkeypatch.delenv("AZURE_OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")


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


@pytest.mark.parametrize("use_api_key", [False, True])
def test_azure_openai_client(monkeypatch, provider_settings, use_api_key):
    monkeypatch.setenv("MODEL_PROVIDER", "azure_openai")
    if use_api_key:
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-key")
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
    auth = {"api_key": "test-key"} if use_api_key else {"credential": credential}
    constructor.assert_called_once_with(
        azure_endpoint="https://example.test",
        api_version="2024-10-21",
        model="test-model",
        **auth,
    )
    assert credential_cls.call_count == (0 if use_api_key else 1)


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
