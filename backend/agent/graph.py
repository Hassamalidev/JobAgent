from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from agent.nodes import (
    search_node,
    extract_node,
    write_node,
    send_node,
    human_review_node,
    review_router,
)
from typing import TypedDict


class AgentState(TypedDict):
    job_title: str
    company: str
    candidate_experience: str
    groq_api_key: str
    gmail_address: str
    gmail_app_password: str
    recipient_email: str
    raw_search_data: str
    extracted_info: str
    cover_letter: str
    feedback: str
    action: str
    status: str


def build_graph():
    memory = MemorySaver()
    graph = StateGraph(AgentState)

    graph.add_node("search",       search_node)
    graph.add_node("extract",      extract_node)
    graph.add_node("write",        write_node)
    graph.add_node("human_review", human_review_node)
    graph.add_node("send",         send_node)

    graph.set_entry_point("search")
    graph.add_edge("search",  "extract")
    graph.add_edge("extract", "write")
    graph.add_edge("write",   "human_review")

    graph.add_conditional_edges(
        "human_review",
        review_router,
        {
            "send":    "send",
            "rewrite": "write"
        }
    )

    graph.add_edge("send", END)

    # Interrupt *before* human_review so the graph pauses after writing the
    # cover letter and waits for the caller to set `action` via update_state.
    return graph.compile(checkpointer=memory, interrupt_before=["human_review"])


agent_graph = build_graph()