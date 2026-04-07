from langgraph.graph import StateGraph, END

from app.agent.state import AgentState
from app.agent.planner import planner
from app.agent.executor import tool_executor
from app.agent.reflector import reflect
from app.agent.finalizer import final_answer
from app.agent.router import route

def build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("planner", planner)
    builder.add_node("tool", tool_executor)
    builder.add_node("reflect", reflect)
    builder.add_node("final", final_answer)

    builder.set_entry_point("planner")

    builder.add_conditional_edges(
        "planner",
        route,
        {
            "tool": "tool",
            "final": "final"
        }
    )

    builder.add_edge("tool", "reflect")
    builder.add_edge("reflect", "planner")
    builder.add_edge("final", END)

    return builder.compile()