import re
from datetime import date

from app.ai.agent.state import Capability

DOCUMENT_TERMS = ("document", "pdf", "uploaded", "file", "statement", "bank statement", "in this document", "according to")
COMPARISON_TERMS = ("compare", "versus", " vs ", "difference", "discrepanc", "reconcile", "match", "against")
PERSONAL_TERMS = ("my ", "i ", "we ", "recorded", "transaction", "spending", "expense", "income", "budget", "savings rate", "savings goal", "account")
FOLLOW_UP_TERMS = ("that", "those", "same", "previous", "last month", "how about", "what about", "which category", "breakdown", "and ")
GENERAL_ADVICE_TERMS = ("explain ", "what is ", "what are ", "how can i ", "how do i ", "tips for ", "general guidance")
USER_DATA_TERMS = ("my ", "recorded", "transaction", "this month", "last month", "previous month", "account")


def _shift_month(value: date, amount: int) -> date:
    index = value.year * 12 + value.month - 1 + amount
    return date(index // 12, index % 12 + 1, 1)


def _has(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def resolve_month(question: str, history: list[str]) -> str | None:
    text = question.lower()
    explicit = re.search(r"\b(20\d{2})[-/](0?[1-9]|1[0-2])(?:[-/]\d{1,2})?\b", text)
    if explicit:
        return f"{explicit.group(1)}-{int(explicit.group(2)):02d}-01"
    if "last month" in text or "previous month" in text:
        return _shift_month(date.today(), -1).isoformat()
    if "this month" in text or "current month" in text:
        return date.today().replace(day=1).isoformat()
    is_follow_up = len(text.split()) <= 8 or _has(text, FOLLOW_UP_TERMS)
    if is_follow_up:
        for previous in reversed(history[-3:]):
            prior = previous.lower()
            explicit = re.search(r"\b(20\d{2})[-/](0?[1-9]|1[0-2])(?:[-/]\d{1,2})?\b", prior)
            if explicit:
                return f"{explicit.group(1)}-{int(explicit.group(2)):02d}-01"
            if "last month" in prior or "previous month" in prior:
                return _shift_month(date.today(), -1).isoformat()
            if "this month" in prior or "current month" in prior:
                return date.today().replace(day=1).isoformat()
    return None


def classify_question(question: str, history: list[str] | None = None, previous_capability: str | None = None) -> Capability:
    text = f" {question.lower()} "
    history = history or []
    has_document = _has(text, DOCUMENT_TERMS)
    has_personal_finance = _has(text, PERSONAL_TERMS)
    if _has(text, GENERAL_ADVICE_TERMS) and not _has(text, USER_DATA_TERMS) and not has_document:
        return "general"
    if has_document and _has(text, COMPARISON_TERMS) and (has_personal_finance or "my " in text or "recorded" in text):
        return "combined"
    if has_document:
        return "documents"
    if has_personal_finance:
        return "finance"
    if previous_capability in ("finance", "combined") and (len(question.split()) <= 8 or _has(text, FOLLOW_UP_TERMS)):
        return "finance"
    if previous_capability in ("documents",) and (len(question.split()) <= 8 or _has(text, FOLLOW_UP_TERMS)):
        return "documents"
    if history and len(question.split()) <= 5:
        return "general"
    return "general"


def select_finance_tools(question: str) -> list[str]:
    text = question.lower()
    month_terms = "month" in text or "monthly" in text or "trend" in text or "compare" in text
    tools: list[str] = []
    if any(word in text for word in ("transaction", "recorded", "reconcile", "discrepanc", "match against")):
        return ["get_transactions"]
    if any(word in text for word in ("budget", "utilisation", "utilization", "limit")):
        tools.append("get_budget_status")
    if any(word in text for word in ("goal", "saving for", "saved toward", "saved towards")):
        tools.append("get_savings_goals")
    if any(word in text for word in ("recommend", "suggest", "improve", "anomal", "unusual")):
        tools.append("get_financial_recommendations")
    if any(word in text for word in ("categor", "highest", "where did", "breakdown", "spend", "expense")):
        tools.append("get_spending_by_category")
    if month_terms and any(word in text for word in ("trend", "compare", "over time", "months")):
        tools.append("get_monthly_trends")
    if not tools:
        tools.append("get_financial_summary")
    return tools


def route_question_node(state: dict) -> dict:
    question = state["question"]
    capability = classify_question(question, state.get("history", []), state.get("previous_capability"))
    month = resolve_month(question, state.get("history", []))
    finance_tools = select_finance_tools(question)
    return {"capability": capability, "month": month,
            "finance_tool_names": finance_tools if capability in ("finance", "combined") else []}


def next_after_route(state: dict) -> str:
    return "finance" if state.get("capability") in ("finance", "combined") else "documents" if state.get("capability") == "documents" else "answer"


def next_after_finance(state: dict) -> str:
    return "documents" if state.get("capability") == "combined" else "answer"
