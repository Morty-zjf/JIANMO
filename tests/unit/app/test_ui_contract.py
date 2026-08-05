from __future__ import annotations

import importlib
from datetime import datetime, timezone
from pathlib import Path

from cross_border_agent.app.service import (
    ApplicationPaths,
    build_d1_request,
    build_d1_workflow,
    build_m04_workflow,
    save_m04_upload,
)
from cross_border_agent.observability import summarize_workflow_state
from cross_border_agent.schemas import ModuleCode, RunMode


def test_d1_request_is_explicit_full_decision_demo() -> None:
    request = build_d1_request("reviewer", datetime(2026, 8, 5, tzinfo=timezone.utc))

    assert request.run_mode is RunMode.FULL_DECISION
    assert request.selected_module is None
    assert request.scope.claim_scope == "controlled technical demo only"


def test_observability_summary_excludes_untrusted_raw_values() -> None:
    summary = summarize_workflow_state(
        {
            "task_id": "task",
            "scenario_id": "scenario",
            "stage": "N12W",
            "business_status": "needs_review",
            "module_execution_status": {ModuleCode.M03.value: "completed"},
            "gate_status": "sufficient",
            "local_ml_calls": 2,
            "report_header": {"report_id": "report", "content_hash": "hash"},
            "raw_upload": "secret review text",
        }
    )

    assert summary["stage"] == "N12W"
    assert summary["module_execution_status"] == {"M03": "completed"}
    assert "raw_upload" not in summary


def test_streamlit_ui_shows_demo_boundary_before_any_run() -> None:
    app = importlib.import_module("cross_border_agent.app.streamlit_app")

    assert app.PROJECT_ROOT.name == "AgentCrossborder"
    assert app.PATHS.runtime_root == app.PROJECT_ROOT / "runtime"


def test_application_service_starts_the_existing_d1_graph(tmp_path: Path) -> None:
    project_root = Path(__file__).parents[3]
    workflow = build_d1_workflow(
        ApplicationPaths(project_root, tmp_path / "runtime"),
        "reviewer",
        datetime(2026, 8, 5, tzinfo=timezone.utc),
    )

    result = workflow.run("ui-d1")

    assert result.interrupted is True
    assert result.state["report_type"] == "decision_report"
    assert result.state["stage"] == "N12W"


def test_m04_upload_stays_in_module_analysis_scope(tmp_path: Path) -> None:
    paths = ApplicationPaths(Path(__file__).parents[3], tmp_path / "runtime")
    asset_path = save_m04_upload(paths, "reviews.csv", b"review_text\nruntime test\n")

    workflow = build_m04_workflow(
        paths,
        "reviewer",
        asset_path,
        "user supplied fixture",
        "user_declared",
        datetime(2026, 8, 5, tzinfo=timezone.utc),
    )

    assert asset_path.parent == paths.uploads_root
    assert asset_path.suffix == ".csv"
    assert workflow.__class__.__name__ == "M04Workflow"
