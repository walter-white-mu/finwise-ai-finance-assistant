import os
from uuid import uuid4
from typing import Any

import httpx
from sqlalchemy.orm import Session

MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "180"))


class OllamaUnavailable(Exception):
    pass


async def _ollama_chat(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Call the existing local Ollama model; orchestration and tool choice live in LangGraph."""
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json={
                "model": MODEL,
                "messages": messages,
                "stream": False,
                "think": False,
            })
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise OllamaUnavailable("Local Ollama is unavailable. Start Ollama and ensure the configured model is installed.") from exc


async def chat(message: str, conversation_id: str | None, db: Session) -> dict[str, Any]:
    from app.ai.agent.graph import agent_graph
    from app.ai.agent.memory import get_context, remember

    identifier = conversation_id or str(uuid4())
    context = get_context(identifier)
    try:
        state = await agent_graph.ainvoke({
            "question": message,
            "conversation_id": identifier,
            "history": context["history"],
            "previous_capability": context["previous_capability"],
            "db": db,
            "finance_results": [],
            "document_context": "",
            "sources": [],
            "errors": [],
            "tools_used": [],
        })
    except OllamaUnavailable:
        raise
    except Exception as exc:
        raise OllamaUnavailable("The local finance agent could not complete this request.") from exc

    remember(identifier, message, state.get("capability", "general"))
    finance_results = state.get("finance_results", [])
    sources = state.get("sources", [])
    answer = state.get("answer", "I couldn't form an answer from the available information.")
    return {
        "answer": answer,
        "assistant_message": answer,
        "conversation_id": identifier,
        "sources": sources,
        "tools_used": state.get("tools_used", []),
        # Keep the previous response field for existing clients; data contains only deterministic results.
        "tool_results": finance_results,
    }


def clear_conversation(conversation_id: str) -> None:
    from app.ai.agent.memory import clear

    clear(conversation_id)
