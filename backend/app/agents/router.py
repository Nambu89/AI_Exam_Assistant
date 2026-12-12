"""Coordinator / router agent.

Cloud mode: a cheap model (``gemini-3.5-flash-lite`` by default) classifies the message.
Offline mode: deterministic keyword routing (also used as the fallback when the
model returns something unexpected).
"""

from __future__ import annotations

import re

from app.agents.prompts import COORDINATOR
from app.clients.agent_factory import make_agent
from app.config import get_settings

VALID_ROUTES = ("tutor", "exam", "analytics")

_KEYWORDS = re.compile(
    r"\b(?:(?P<exam>exams?|tests?|quiz(?:zes)?|practi[cs]e|questions)"
    r"|(?P<analytics>progress|weak(?:ness(?:es)?)?|improv(?:e(?:s|d|ments?)?|ing)"
    r"|recommend(?:s|ed|ing|ations)?|advice|statistics?|scores?|how am i))\b",
    re.IGNORECASE,
)


def keyword_route(message: str) -> str:
    matches = {match.lastgroup for match in _KEYWORDS.finditer(message)}
    if "exam" in matches:
        return "exam"
    if "analytics" in matches:
        return "analytics"
    return "tutor"


class CoordinatorAgent:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._agent = make_agent(
            name="coordinator",
            instructions=COORDINATOR,
            model=self._settings.router_model,
            offline_fn=lambda msg: keyword_route(msg),
        )

    async def route(self, message: str) -> str:
        result = await self._agent.run(message)
        route = result.text.strip().lower().replace(".", "").replace(",", "")
        route = route.split()[0] if route else ""
        return route if route in VALID_ROUTES else keyword_route(message)
