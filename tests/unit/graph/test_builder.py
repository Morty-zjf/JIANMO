from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.graph import M04Dependencies, M04Workflow
from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    DataSource,
    ModuleCode,
    RunMode,
)
from cross_border_agent.storage import ArtifactStore

NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)


@pytest.mark.local_assets
def test_real_r1_slice_runs_degraded_to_interrupt_and_resume_without_reanalysis(
    tmp_path: Path,
) -> None:
    source_path = _r1_slice(tmp_path)
    workflow = M04Workflow(_dependencies(tmp_path, source_path), tmp_path / "checkpoints")

    waiting = workflow.run("r1-m04")

    assert waiting.interrupted is True
    assert waiting.state["stage"] == "N12W"
    assert waiting.state["business_status"] == "needs_review"
    assert waiting.state["readiness_status"] == "degraded"
    assert waiting.state["local_ml_calls"] == 2
    assert "M03" not in str(waiting.state)
    report = waiting.state["report_header"]
    assert report["review_status"] == "needs_review"

    restored = M04Workflow(_dependencies(tmp_path, source_path), tmp_path / "checkpoints")
    accepted = restored.resume(
        "r1-m04",
        {
            "report_id": report["report_id"],
            "report_version": report["report_version"],
            "report_hash": report["content_hash"],
            "actor_id": "reviewer-1",
            "action": "accept",
            "explicit_confirmation": True,
            "idempotency_key": "r1-approval-1",
        },
    )

    assert accepted.state["stage"] == "N12A"
    assert accepted.state["business_status"] == "accepted"
    assert accepted.state["local_ml_calls"] == 2
    exported = restored.export("r1-m04")
    assert exported.state["stage"] == "N12E"
    assert Path(exported.state["export_path"]).is_file()


def test_blocked_m04_stops_at_input_required_without_review_or_result(tmp_path: Path) -> None:
    source = tmp_path / "blocked.csv"
    source.write_text("rating,unknown_text\n5,hello\n", encoding="utf-8")
    workflow = M04Workflow(
        _dependencies(tmp_path, source, {"rating": "rating", "review_text": "Comment"}),
        tmp_path / "checkpoints",
    )

    result = workflow.run("blocked-m04")

    assert result.interrupted is False
    assert result.state["stage"] == "NXI"
    assert result.state["business_status"] == "waiting_for_input"
    assert "module_result_id" not in result.state
    assert "report_header" not in result.state


@pytest.mark.local_assets
def test_resume_rejects_stale_approval_without_export(tmp_path: Path) -> None:
    source_path = _r1_slice(tmp_path)
    workflow = M04Workflow(_dependencies(tmp_path, source_path), tmp_path / "checkpoints")
    waiting = workflow.run("stale")
    report = waiting.state["report_header"]

    with pytest.raises(ValueError, match="APPROVAL_VERSION_CONFLICT"):
        workflow.resume(
            "stale",
            {
                "report_id": report["report_id"],
                "report_version": 99,
                "report_hash": report["content_hash"],
                "actor_id": "reviewer-1",
                "action": "accept",
                "explicit_confirmation": True,
                "idempotency_key": "stale-approval",
            },
        )
    with pytest.raises(ValueError, match="APPROVAL_REQUIRED"):
        workflow.export("stale")


def _dependencies(
    tmp_path: Path, source_path: Path, field_mapping: dict[str, str] | None = None
) -> M04Dependencies:
    task_id, scenario_id = uuid4(), uuid4()
    return M04Dependencies(
        request=AnalysisRequest(
            task_id=task_id,
            scenario_id=scenario_id,
            request_version=1,
            run_mode=RunMode.MODULE_ANALYSIS,
            selected_module=ModuleCode.M04,
            objective="R1 review analysis",
            scope=AnalysisScope(claim_scope="R1 fixed evaluation slice only"),
            requested_by="t10-test",
            requested_at=NOW,
        ),
        source=DataSource(
            source_id=uuid4(),
            source_name="R1 local POC fixed slice",
            source_type="user_upload",
            official=False,
            real_time=False,
            license_or_permission="local_poc",
            retrieved_at=NOW,
            data_version="r1-local-poc-20260803",
        ),
        asset_path=source_path,
        field_mapping=field_mapping or {"rating": "Rating", "review_text": "Comment"},
        schema_version="r1-local-poc-20260803",
        readiness_config_path=Path("configs/readiness/module_rules.yaml"),
        model_config_path=Path("configs/models.yaml"),
        gate_config_path=Path("configs/gates/module_m04_poc.yaml"),
        store=ArtifactStore(tmp_path / "artifacts"),
        audit_path=tmp_path / "approval" / "audit.jsonl",
        exports_root=tmp_path / "exports",
        evaluated_at=NOW,
    )


def _r1_slice(tmp_path: Path) -> Path:
    source = Path("data/raw/shopee_comment_datasets_annotated.csv")
    with source.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        selected = [row for index, row in enumerate(reader, start=1) if index in {1, 100, 1000}]
        headers = reader.fieldnames
    assert headers is not None and len(selected) == 3
    target = tmp_path / "r1-fixed-slice.csv"
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        writer.writerows(selected)
    return target
