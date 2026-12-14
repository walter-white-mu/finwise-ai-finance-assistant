"""Allowlisted adapter around the existing deterministic, read-only finance tools."""

from typing import Any
from sqlalchemy.orm import Session

from app.ai.tools import run_tool

READ_ONLY_FINANCE_TOOLS = frozenset({
    "get_financial_summary",
    "get_transactions",
    "get_spending_by_category",
    "get_monthly_trends",
    "get_savings_goals",
    "get_budget_status",
    "get_financial_recommendations",
})


def execute_finance_tool(name: str, arguments: dict[str, Any], db: Session) -> dict | list:
    if name not in READ_ONLY_FINANCE_TOOLS:
        raise ValueError("Only approved read-only finance tools are available to the agent")
    return run_tool(name, arguments, db)
