"""Tests for grounding exam validation in the generation context."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.agents.exam_agent import ExamAgent
from app.agents.question_generator_agent import QuestionGeneratorAgent
from app.knowledge.base import RetrievalResult, SearchMode
from app.models.schemas import Exam


@pytest.mark.asyncio
@pytest.mark.parametrize("context", ["Study material for the topic.", ""])
async def test_exam_validation_uses_retrieved_context(context):
    settings = SimpleNamespace(is_offline=False, chat_model="chat", reasoning_model="judge")
    retriever = SimpleNamespace(search=AsyncMock(return_value=RetrievalResult(context=context)))
    questions = [
        {
            "stem": f"Question {i}?",
            "options": {"A": "one", "B": "two", "C": "three", "D": "four"},
            "correct": "A",
            "explanation": "Explanation",
            "topic": "Topic",
        }
        for i in range(2)
    ]
    generator = SimpleNamespace(
        run=AsyncMock(return_value=SimpleNamespace(text=json.dumps(questions)))
    )
    judge = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(text='{"valid": true}')))
    with (
        patch("app.agents.question_generator_agent.get_settings", return_value=settings),
        patch("app.agents.question_generator_agent.get_retriever", return_value=retriever),
        patch("app.agents.question_generator_agent.make_agent", return_value=generator),
        patch("app.agents.validator_agent.get_settings", return_value=settings),
        patch("app.agents.validator_agent.make_agent", return_value=judge) as make_judge,
    ):
        exam = await ExamAgent().generate_exam("subject", ["topic"], 2)

    assert len(exam.questions) == 2
    retriever.search.assert_awaited_once_with(
        "Key testable concepts for subject: topic", SearchMode.GLOBAL
    )
    assert f"CONTEXT:\n{context}\n\n" in generator.run.await_args.args[0]
    assert make_judge.call_args.kwargs["model"] == "judge"
    assert judge.run.await_count == (2 if context else 0)
    for call, question in zip(judge.run.await_args_list, exam.questions, strict=False):
        assert f"CONTEXT:\n{context}\n\nQUESTION: {question.stem}\n" in call.args[0]


@pytest.mark.asyncio
async def test_generate_remains_compatible_and_fallback_keeps_context():
    settings = SimpleNamespace(is_offline=False, chat_model="chat")
    retriever = SimpleNamespace(
        search=AsyncMock(return_value=RetrievalResult(context="Retrieved material"))
    )
    generator = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(text="invalid JSON")))
    with (
        patch("app.agents.question_generator_agent.get_settings", return_value=settings),
        patch("app.agents.question_generator_agent.get_retriever", return_value=retriever),
        patch("app.agents.question_generator_agent.make_agent", return_value=generator),
    ):
        agent = QuestionGeneratorAgent()
        exam, context = await agent.generate_with_context("az-900", [], 1)
        legacy_exam = await agent.generate("az-900", [], 1)

    assert isinstance(exam, Exam)
    assert exam.questions
    assert context == "Retrieved material"
    assert isinstance(legacy_exam, Exam)
    assert legacy_exam.questions


@pytest.mark.asyncio
async def test_offline_exam_does_not_retrieve_or_use_judge():
    settings = SimpleNamespace(is_offline=True, chat_model="chat", reasoning_model="judge")
    retriever = SimpleNamespace(search=AsyncMock())
    model = SimpleNamespace(run=AsyncMock())
    with (
        patch("app.agents.question_generator_agent.get_settings", return_value=settings),
        patch("app.agents.question_generator_agent.get_retriever", return_value=retriever),
        patch("app.agents.question_generator_agent.make_agent", return_value=model),
        patch("app.agents.validator_agent.get_settings", return_value=settings),
        patch("app.agents.validator_agent.make_agent", return_value=model),
    ):
        exam = await ExamAgent().generate_exam("az-900", [], 2)

    assert len(exam.questions) == 2
    retriever.search.assert_not_awaited()
    model.run.assert_not_awaited()
