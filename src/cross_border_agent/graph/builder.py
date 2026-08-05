"""M04 and full-decision StateGraph builders."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .nodes import FullDecisionDependencies, M04Dependencies, create_full_nodes, create_nodes
from .state import FullDecisionWorkflowState, M04WorkflowState


def build_m04_graph(dependencies: M04Dependencies, checkpointer):  # type: ignore[no-untyped-def]
    nodes = create_nodes(dependencies)
    graph = StateGraph(M04WorkflowState)
    for name in (
        "initialize",
        "prepare",
        "route",
        "review",
        "gate",
        "module_report",
        "gap_report",
        "await_review",
        "apply_user_action",
        "input_required",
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


def build_full_decision_graph(dependencies: FullDecisionDependencies, checkpointer):  # type: ignore[no-untyped-def]
    """Compose the existing module executors; the Graph owns no business algorithm."""
    nodes = create_full_nodes(dependencies)
    graph = StateGraph(FullDecisionWorkflowState)
    for name in (
        "initialize",
        "m03",
        "m04",
        "m05",
        "m06",
        "m07",
        "m08",
        "full_gate",
        "decision_report",
        "gap_report",
        "await_review",
        "apply_user_action",
    ):
        graph.add_node(name, nodes[name])
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "m03")
    graph.add_edge("initialize", "m04")
    graph.add_edge("initialize", "m05")
    graph.add_edge("initialize", "m06")
    graph.add_edge("initialize", "m08")
    graph.add_edge("m03", "m07")
    graph.add_edge("m06", "m07")
    graph.add_edge("m03", "full_gate")
    graph.add_edge("m04", "full_gate")
    graph.add_edge("m05", "full_gate")
    graph.add_edge("m06", "full_gate")
    graph.add_edge("m07", "full_gate")
    graph.add_edge("m08", "full_gate")
    graph.add_conditional_edges(
        "full_gate",
        nodes["route_gate"],
        {"decision_report": "decision_report", "gap_report": "gap_report"},
    )
    graph.add_edge("decision_report", "await_review")
    graph.add_edge("gap_report", "await_review")
    graph.add_edge("await_review", "apply_user_action")
    graph.add_edge("apply_user_action", END)
    return graph.compile(checkpointer=checkpointer)
