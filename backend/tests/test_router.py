"""Offline tests for coordinator routing."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.agents.router import CoordinatorAgent, keyword_route


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Prepare an exam", "exam"),
        ("Give me a test", "exam"),
        ("Start a quiz", "exam"),
        ("I want to practice", "exam"),
        ("Ask a question", "tutor"),
        ("Ask me 5 questions about storage", "exam"),
        ("I want to practise", "exam"),
        ("Give me a practice test", "exam"),
        ("Quiz me on networking", "exam"),
        ("Prepare exams", "exam"),
        ("Give me tests and quizzes", "exam"),
        ("Show my progress", "analytics"),
        ("What are my weak topics?", "analytics"),
        ("What are my weaknesses?", "analytics"),
        ("How can I improve?", "analytics"),
        ("How am I improving?", "analytics"),
        ("Recommend a topic", "analytics"),
        ("Give me study recommendations", "analytics"),
        ("Give me advice", "analytics"),
        ("Show my statistics", "analytics"),
        ("What is my score?", "analytics"),
        ("How am I doing?", "analytics"),
        ("Explain cloud storage", "tutor"),
        ("START A QuIz", "exam"),
        ("MY PROGRESS", "analytics"),
        ("Show my score on the exam", "exam"),
        ("Give me recommendations for my exam", "exam"),
        ("What is the latest Azure service?", "tutor"),
        ("I have a question about IaaS", "tutor"),
        ("Explain a recommendation engine", "tutor"),
    ],
)
def test_keyword_route(message, expected):
    assert keyword_route(message) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("answer", "message", "expected"),
    [
        ("  Exam.  ", "Explain storage", "exam"),
        ("   ", "Start an exam", "exam"),
        ("", "Show my progress", "analytics"),
        ("...", "Explain storage", "tutor"),
        ("unknown", "Show my progress", "analytics"),
    ],
)
async def test_coordinator_route(answer, message, expected):
    agent = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(text=answer)))
    with patch("app.agents.router.make_agent", return_value=agent) as make_agent:
        coordinator = CoordinatorAgent()
        assert await coordinator.route(message) == expected

    make_agent.assert_called_once()
    agent.run.assert_awaited_once_with(message)
