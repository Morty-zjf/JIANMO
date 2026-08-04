"""M04-only T10 StateGraph; no full-decision nodes are reachable."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .nodes import M04Dependencies, create_nodes
from .state import M04WorkflowState


def build_m04_graph(dependencies: M04Dependencies, checkpointer):  # type: ignore[no-untyped-def]
    nodes = create_nodes(dependencies)
    graph = StateGraph(M04WorkflowState)
    for name in (
        "initialize", "prepare", "route", "review", "gate", "module_report", "gap_report",
        "await_review", "apply_user_action", "input_required",
    ):
        graph.add_node(name, nodes[name])
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "prepare")
    graph.add_edge("prepare", "route")
    graph.add_conditional_edges(
        "route", nodes["route_next"], {"review": "review", "input_required": "input_required"}
    )
    graph.add_edge("review", "gate")
    graph.add_conditional_edges(
        "gate", nodes["route_gate"], {"module_report": "module_report", "gap_report": "gap_report"}
    )
    graph.add_edge("module_report", "await_review")
    graph.add_edge("gap_report", "await_review")
    graph.add_edge("await_review", "apply_user_action")
    graph.add_edge("apply_user_action", END)
    graph.add_edge("input_required", END)
    return graph.compile(checkpointer=checkpointer)
