"""Application service for the T18 full-decision paused workflow."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from langgraph.types import Command

from cross_border_agent.schemas import AnalysisRequest, ModuleCode
from cross_border_agent.storage import ArtifactStore

from .builder import build_full_decision_graph
from .checkpoint import FileCheckpointStore, PersistentMemorySaver
from .d1_runner import D1FullModuleRunner
from .nodes import FullDecisionDependencies, FullModuleRun


@dataclass(frozen=True)
class FullDecisionWorkflowResult:
    state: dict[str, object]
    interrupted: bool


class FullDecisionWorkflow:
    """Run and explicitly resume a full decision report; no automatic approval occurs."""

    def __init__(self, dependencies: FullDecisionDependencies, checkpoint_root: Path) -> None:
        self._semantic_checkpoints = FileCheckpointStore(checkpoint_root / "semantic")
        self._checkpointer = PersistentMemorySaver(checkpoint_root / "langgraph")
        self._graph = build_full_decision_graph(dependencies, self._checkpointer)

    def run(self, key: str) -> FullDecisionWorkflowResult:
        result = self._graph.invoke({"state_version": 0, "local_ml_calls": 0}, self._config(key))
        state = self._state(key, result)
        interrupted = "__interrupt__" in result
        if interrupted:
            state["stage"] = "N12W"
        self._checkpoint(key, state)
        return FullDecisionWorkflowResult(state, interrupted)

    def resume(self, key: str, approval_command: dict[str, object]) -> FullDecisionWorkflowResult:
        result = self._graph.invoke(Command(resume=approval_command), self._config(key))
        state = self._state(key, result)
        self._checkpoint(key, state)
        return FullDecisionWorkflowResult(state, False)

    def _state(self, key: str, result: dict[str, object]) -> dict[str, object]:
        if result and "stage" in result:
            return {name: value for name, value in result.items() if name != "__interrupt__"}
        snapshot = self._graph.get_state(self._config(key))
        if not snapshot.values:
            raise ValueError("CHECKPOINT_INTEGRITY_ERROR")
        return dict(snapshot.values)

    def _checkpoint(self, key: str, state: dict[str, object]) -> None:
        if not isinstance(state.get("stage"), str):
            raise ValueError("CHECKPOINT_INTEGRITY_ERROR")
        self._semantic_checkpoints.write(f"{key}-{state['stage']}", state)

    @staticmethod
    def _config(key: str) -> dict[str, object]:
        if not key or "/" in key or "\\" in key or ".." in key:
            raise ValueError("CHECKPOINT_INTEGRITY_ERROR")
        return {"configurable": {"thread_id": key}}


def build_d1_full_workflow(
    *,
    request: AnalysisRequest,
    run_module: Callable[[ModuleCode], FullModuleRun] | None = None,
    project_root: Path,
    artifacts_root: Path,
    checkpoint_root: Path,
    audit_path: Path,
    evaluated_at: datetime,
) -> FullDecisionWorkflow:
    """Assemble the user-callable D1 workflow around real module executors."""
    demo_root = project_root / "demo"
    required_files = (
        demo_root / "gate_config.json",
        demo_root / "scoring_config.json",
        demo_root / "score_inputs.json",
    )
    if not all(path.is_file() for path in required_files):
        raise ValueError("D1_PACKAGE_INTEGRITY_ERROR")
    store = ArtifactStore(artifacts_root)
    module_runner = run_module or D1FullModuleRunner(request, demo_root, evaluated_at, store)
    return FullDecisionWorkflow(
        FullDecisionDependencies(
            request=request,
            run_module=module_runner,
            gate_config_path=required_files[0],
            scoring_config_path=required_files[1],
            score_inputs_path=required_files[2],
            store=store,
            evaluated_at=evaluated_at,
            audit_path=audit_path,
        ),
        checkpoint_root,
    )
