"""Application service for the T10 M04-only paused workflow."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from langgraph.types import Command

from .builder import build_m04_graph
from .checkpoint import FileCheckpointStore, PersistentMemorySaver
from .nodes import M04Dependencies, create_nodes


@dataclass(frozen=True)
class M04WorkflowResult:
    state: dict[str, object]
    interrupted: bool


class M04Workflow:
    """Run, explicitly resume, and separately export one M04 report version."""

    def __init__(self, dependencies: M04Dependencies, checkpoint_root: Path) -> None:
        self._dependencies = dependencies
        self._semantic_checkpoints = FileCheckpointStore(checkpoint_root / "semantic")
        self._checkpointer = PersistentMemorySaver(checkpoint_root / "langgraph")
        self._graph = build_m04_graph(dependencies, self._checkpointer)

    def run(self, key: str) -> M04WorkflowResult:
        result = self._graph.invoke(
            {"state_version": 0}, self._config(key)
        )
        state = self._state(key, result)
        interrupted = "__interrupt__" in result
        if interrupted:
            # The interrupt does not return from its node, so persist its explicit
            # N12W waiting state alongside LangGraph's resumable checkpoint.
            state["stage"] = "N12W"
        self._checkpoint(key, state)
        return M04WorkflowResult(state, interrupted)

    def resume(self, key: str, approval_command: dict[str, object]) -> M04WorkflowResult:
        result = self._graph.invoke(Command(resume=approval_command), self._config(key))
        state = self._state(key, result)
        self._checkpoint(key, state)
        return M04WorkflowResult(state, False)

    def export(self, key: str) -> M04WorkflowResult:
        state = self._state(key, {})
        result = create_nodes(self._dependencies)["export_report"](state)
        merged = {**state, **result}
        self._checkpoint(key, merged)
        return M04WorkflowResult(merged, False)

    def _state(self, key: str, result: dict[str, object]) -> dict[str, object]:
        if result and "stage" in result:
            return {name: value for name, value in result.items() if name != "__interrupt__"}
        snapshot = self._graph.get_state(self._config(key))
        if not snapshot.values:
            raise ValueError("CHECKPOINT_INTEGRITY_ERROR")
        return dict(snapshot.values)

    def _checkpoint(self, key: str, state: dict[str, object]) -> None:
        stage = state.get("stage")
        if not isinstance(stage, str):
            raise ValueError("CHECKPOINT_INTEGRITY_ERROR")
        self._semantic_checkpoints.write(f"{key}-{stage}", state)

    @staticmethod
    def _config(key: str) -> dict[str, object]:
        if not key or "/" in key or "\\" in key or ".." in key:
            raise ValueError("CHECKPOINT_INTEGRITY_ERROR")
        return {"configurable": {"thread_id": key}}
