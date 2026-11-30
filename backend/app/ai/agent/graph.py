from langgraph.graph import END, START, StateGraph

from app.ai.agent.nodes import document_retrieval_node, finance_tools_node, generate_answer_node
from app.ai.agent.router import next_after_finance, next_after_route, route_question_node
from app.ai.agent.state import AgentState


def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("route_question", route_question_node)
    workflow.add_node("finance_tools", finance_tools_node)
    workflow.add_node("document_retrieval", document_retrieval_node)
    workflow.add_node("generate_answer", generate_answer_node)
    workflow.add_edge(START, "route_question")
    workflow.add_conditional_edges("route_question", next_after_route, {
        "finance": "finance_tools", "documents": "document_retrieval", "answer": "generate_answer",
    })
    workflow.add_conditional_edges("finance_tools", next_after_finance, {
        "documents": "document_retrieval", "answer": "generate_answer",
    })
    workflow.add_edge("document_retrieval", "generate_answer")
    workflow.add_edge("generate_answer", END)
    return workflow.compile()


agent_graph = build_graph()
