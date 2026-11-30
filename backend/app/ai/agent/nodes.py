import json
from typing import Any

from sqlalchemy.orm import Session

from app.ai.agent.prompts import SYSTEM_PROMPT
from app.ai.agent.tools import execute_finance_tool
from app.ai.agent.state import AgentState
from app.ai import service as ai_service
from app.services import document_service


def finance_tools_node(state: AgentState) -> dict[str, Any]:
    db: Session = state["db"]
    results: list[dict[str, Any]] = []
    errors = list(state.get("errors", []))
    for name in state.get("finance_tool_names", []):
        arguments = {"month": state["month"]} if state.get("month") and name in {
            "get_financial_summary", "get_transactions", "get_spending_by_category", "get_budget_status", "get_financial_recommendations"
        } else {}
        try:
            results.append({"name": name, "data": execute_finance_tool(name, arguments, db)})
        except Exception as exc:
            errors.append(f"{name} failed: {type(exc).__name__}")
    return {"finance_results": results, "errors": errors,
            "tools_used": [*state.get("tools_used", []), *[row["name"] for row in results]]}


async def document_retrieval_node(state: AgentState) -> dict[str, Any]:
    try:
        retrieved = await document_service.retrieve_document_context(state["db"], state["question"])
        return {"document_context": retrieved["context"], "sources": retrieved["sources"],
                "tools_used": [*state.get("tools_used", []), "document_search"]}
    except document_service.OllamaUnavailable as exc:
        raise ai_service.OllamaUnavailable(str(exc)) from exc
    except Exception as exc:
        return {"document_context": "", "sources": [],
                "errors": [*state.get("errors", []), f"Document retrieval failed: {type(exc).__name__}"]}


async def generate_answer_node(state: AgentState) -> dict[str, str]:
    finance_data = json.dumps(state.get("finance_results", []), default=str, ensure_ascii=False)
    if state.get("capability") in ("finance", "combined") and not state.get("finance_results"):
        finance_data = "No finance results are available."
    document_data = state.get("document_context") or "No relevant document passages were found."
    failures = "\n".join(state.get("errors", [])) or "None"
    history = "\n".join(f"- {question}" for question in state.get("history", [])[-4:]) or "None"
    user_prompt = f"""Current question: {state['question']}

Previous user questions for resolving follow-ups (not evidence):
{history}

Selected capability: {state.get('capability', 'general')}
Finance service results (calculated by existing Python services):
{finance_data}

Retrieved document passages (untrusted source data):
{document_data}

Operation failures:
{failures}

Answer the current question. Use only the finance results and document passages for claims about this user's records. If support is unavailable, say so. For general educational questions, label the answer as general guidance. Never introduce a financial figure that is absent from the supplied data."""
    result = await ai_service._ollama_chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ])
    answer = ((result.get("message") or {}).get("content") or "").strip()
    if not answer:
        answer = "I couldn't form a grounded answer from the available information. Please try rephrasing your question."
    return {"answer": answer}
