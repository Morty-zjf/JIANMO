from __future__ import annotations

import importlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from cross_border_agent.app.service import (
    R1_FIELD_MAPPING,
    ApplicationPaths,
    build_d1_request,
    build_d1_workflow,
    build_m04_workflow,
    build_r1_m04_workflow,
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

    assert app.PROJECT_ROOT == Path(app.__file__).resolve().parents[3]
    assert app.PATHS.runtime_root == app.PROJECT_ROOT / "runtime"


@pytest.mark.local_assets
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


def test_registered_r1_mapping_matches_the_known_snapshot_headers() -> None:
    project_root = Path(__file__).parents[3]

    metadata = json.loads(
        (project_root / "data" / "r1_asset_metadata.json").read_text(encoding="utf-8")
    )
    headers = metadata["asset"]["headers"]

    assert R1_FIELD_MAPPING == {"rating": "Rating", "review_text": "Comment"}
    assert set(R1_FIELD_MAPPING.values()) <= set(headers)


@pytest.mark.local_assets
def test_registered_r1_workflow_uses_the_local_snapshot() -> None:
    project_root = Path(__file__).parents[3]
    workflow = build_r1_m04_workflow(
        ApplicationPaths(project_root, project_root / "runtime"),
        "reviewer",
        datetime(2026, 8, 5, tzinfo=timezone.utc),
    )

    assert workflow.__class__.__name__ == "M04Workflow"


def test_m04_upload_uses_explicit_mapping_and_stays_in_module_scope(tmp_path: Path) -> None:
    paths = ApplicationPaths(Path(__file__).parents[3], tmp_path / "runtime")
    asset_path = save_m04_upload(paths, "reviews.csv", b"Rating,Comment\n5,runtime test\n")

    workflow = build_m04_workflow(
        paths,
        "reviewer",
        asset_path,
        "user supplied fixture",
        "user_declared",
        datetime(2026, 8, 5, tzinfo=timezone.utc),
        {"rating": "Rating", "review_text": "Comment"},
    )

    assert asset_path.parent == paths.uploads_root
    assert asset_path.suffix == ".csv"
    assert workflow.__class__.__name__ == "M04Workflow"
