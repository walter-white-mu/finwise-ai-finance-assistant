from typing import Any, Literal, TypedDict

Capability = Literal["finance", "documents", "combined", "general"]


class AgentState(TypedDict, total=False):
    question: str
    conversation_id: str
    history: list[str]
    previous_capability: str | None
    db: Any
    capability: Capability
    month: str | None
    finance_tool_names: list[str]
    finance_results: list[dict[str, Any]]
    document_context: str
    sources: list[dict[str, Any]]
    errors: list[str]
    tools_used: list[str]
    answer: str
