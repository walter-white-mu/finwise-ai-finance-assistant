import asyncio
from datetime import date
from decimal import Decimal

import pytest

from app.ai import service as ai_service
from app.ai.agent import memory
from app.ai.agent.router import classify_question, resolve_month
from app.ai.agent.tools import READ_ONLY_FINANCE_TOOLS, execute_finance_tool
from app.db.models import Transaction


@pytest.mark.parametrize(("question", "expected"), [
    ("How much did I spend last month?", "finance"),
    ("What does my bank statement say about the closing balance?", "documents"),
    ("Compare my recorded transactions against my bank statement", "combined"),
    ("Explain compound interest in simple terms", "general"),
])
def test_question_routing(question, expected):
    assert classify_question(question) == expected


def test_document_follow_up_uses_previous_capability():
    assert classify_question("What about page two?", ["What is in my uploaded PDF?"], "documents") == "documents"


def test_month_carries_into_short_follow_up():
    current = date.today().replace(day=1)
    previous_index = current.year * 12 + current.month - 2
    expected = date(previous_index // 12, previous_index % 12 + 1, 1).isoformat()
    assert resolve_month("Which category was highest?", ["How much did I spend last month?"]) == expected


def test_general_question_skips_finance_and_document_tools(db, monkeypatch):
    seen = {}

    async def fake_ollama(messages):
        seen["prompt"] = messages[-1]["content"]
        return {"message": {"content": "General guidance: start with a simple monthly budget."}}

    monkeypatch.setattr(ai_service, "_ollama_chat", fake_ollama)
    response = asyncio.run(ai_service.chat("How can I start budgeting?", "general-chat", db))
    assert response["tools_used"] == []
    assert response["sources"] == []
    assert "Selected capability: general" in seen["prompt"]


def test_combined_question_uses_finance_and_document_results(db, monkeypatch):
    from app.services import document_service

    db.add(Transaction(type="EXPENSE", description="Rent", amount=Decimal("900.00"), category="Housing", transaction_date=date.today()))
    db.commit()
    seen = {}

    async def fake_retrieve(_db, _question):
        return {"context": "Bank statement lists a rent payment of INR 900.00.", "sources": [{
            "document_id": "doc-1", "document_name": "statement.pdf", "page_number": 2,
            "excerpt": "Rent payment INR 900.00", "similarity": 0.91,
        }]}

    async def fake_ollama(messages):
        seen["prompt"] = messages[-1]["content"]
        return {"message": {"content": "The statement and recorded rent amount are both INR 900.00 (statement.pdf, page 2)."}}

    monkeypatch.setattr(document_service, "retrieve_document_context", fake_retrieve)
    monkeypatch.setattr(ai_service, "_ollama_chat", fake_ollama)
    response = asyncio.run(ai_service.chat("Compare my recorded transactions against my bank statement", "combined-chat", db))

    assert response["tools_used"] == ["get_transactions", "document_search"]
    assert response["sources"][0]["document_name"] == "statement.pdf"
    assert "Bank statement lists a rent payment of INR 900.00" in seen["prompt"]
    assert "Housing" in seen["prompt"]


def test_document_question_routes_to_retrieval_and_returns_source(db, monkeypatch):
    from app.services import document_service

    async def fake_retrieve(_db, _question):
        return {"context": "Closing balance: INR 1,250.00.", "sources": [{
            "document_id": "doc-2", "document_name": "bank.pdf", "page_number": 1,
            "excerpt": "Closing balance: INR 1,250.00", "similarity": 0.8,
        }]}

    async def fake_ollama(_messages):
        return {"message": {"content": "The closing balance is INR 1,250.00 (bank.pdf, page 1)."}}

    monkeypatch.setattr(document_service, "retrieve_document_context", fake_retrieve)
    monkeypatch.setattr(ai_service, "_ollama_chat", fake_ollama)
    response = asyncio.run(ai_service.chat("What is the closing balance in my uploaded bank statement?", "doc-chat", db))
    assert response["tools_used"] == ["document_search"]
    assert response["sources"][0]["page_number"] == 1
    assert response["tool_results"] == []


def test_finance_tool_failure_is_passed_to_answer_model(db, monkeypatch):
    from app.ai.agent import nodes

    seen = {}

    def fail_tool(*_args, **_kwargs):
        raise RuntimeError("database unavailable")

    async def fake_ollama(messages):
        seen["prompt"] = messages[-1]["content"]
        return {"message": {"content": "I couldn't retrieve your spending data just now."}}

    monkeypatch.setattr(nodes, "execute_finance_tool", fail_tool)
    monkeypatch.setattr(ai_service, "_ollama_chat", fake_ollama)
    response = asyncio.run(ai_service.chat("How much did I spend this month?", "failure-chat", db))
    assert "get_spending_by_category failed: RuntimeError" in seen["prompt"]
    assert response["tool_results"] == []


def test_missing_financial_data_comes_from_services(db, monkeypatch):
    seen = {}

    async def fake_ollama(messages):
        seen["prompt"] = messages[-1]["content"]
        return {"message": {"content": "There are no recorded transactions for this month."}}

    monkeypatch.setattr(ai_service, "_ollama_chat", fake_ollama)
    response = asyncio.run(ai_service.chat("What is my savings rate this month?", "empty-chat", db))
    assert '"total_income": "0.00"' in seen["prompt"]
    assert response["tool_results"][0]["name"] == "get_financial_summary"


def test_agent_has_no_write_tools(db):
    assert all(name.startswith("get_") for name in READ_ONLY_FINANCE_TOOLS)
    with pytest.raises(ValueError, match="read-only"):
        execute_finance_tool("delete_transaction", {"transaction_id": 1}, db)


def test_conversation_memory_retains_questions_not_answers_or_tool_results():
    memory.clear("memory-test")
    memory.remember("memory-test", "How much did I spend last month?", "finance")
    context = memory.get_context("memory-test")
    assert context["history"] == ["How much did I spend last month?"]
    assert context["previous_capability"] == "finance"
    memory.clear("memory-test")


def test_conversation_follow_up_carries_month_into_finance_tool(db, monkeypatch):
    from app.ai.agent import nodes

    seen_months = []
    real_execute = nodes.execute_finance_tool

    def capture_month(name, arguments, session):
        seen_months.append(arguments.get("month"))
        return real_execute(name, arguments, session)

    async def fake_ollama(_messages):
        return {"message": {"content": "Here is the requested spending information."}}

    monkeypatch.setattr(nodes, "execute_finance_tool", capture_month)
    monkeypatch.setattr(ai_service, "_ollama_chat", fake_ollama)
    first = asyncio.run(ai_service.chat("How much did I spend last month?", "continuity-chat", db))
    asyncio.run(ai_service.chat("Which category was highest?", first["conversation_id"], db))

    assert len(seen_months) == 2
    assert seen_months[0] == seen_months[1]
    memory.clear("continuity-chat")
