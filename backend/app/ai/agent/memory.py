from collections import OrderedDict
from typing import Any

MAX_CONVERSATIONS = 100
MAX_QUESTIONS = 8
_conversations: OrderedDict[str, dict[str, Any]] = OrderedDict()


def get_context(conversation_id: str) -> dict[str, Any]:
    context = _conversations.get(conversation_id, {"history": [], "capability": None})
    _conversations.move_to_end(conversation_id) if conversation_id in _conversations else None
    return {"history": list(context["history"]), "previous_capability": context["capability"]}


def remember(conversation_id: str, question: str, capability: str) -> None:
    context = _conversations.setdefault(conversation_id, {"history": [], "capability": None})
    # Keep only questions and routing metadata; never retain retrieved records, excerpts, or model answers.
    context["history"] = [*context["history"], question][-MAX_QUESTIONS:]
    context["capability"] = capability
    _conversations.move_to_end(conversation_id)
    while len(_conversations) > MAX_CONVERSATIONS:
        _conversations.popitem(last=False)


def clear(conversation_id: str) -> None:
    _conversations.pop(conversation_id, None)
