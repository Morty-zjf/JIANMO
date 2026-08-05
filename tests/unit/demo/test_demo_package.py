"""Contract checks for the controlled D1/D2 technical-demo package."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

DEMO_ROOT = Path(__file__).parents[3] / "demo"


def _json(path: str) -> dict:
    return json.loads((DEMO_ROOT / path).read_text(encoding="utf-8"))


def test_d1_manifest_covers_all_committed_data_assets_with_content_hashes() -> None:
    manifest = _json("manifest.json")
    expected_assets = {
        "request.json",
        "products.csv",
        "reviews.csv",
        "policies/portable_blender_ph_demo.md",
        "logistics_rates.csv",
        "cost_rates.csv",
        "inventory.json",
        "gate_config.json",
        "scoring_config.json",
        "score_inputs.json",
    }

    assert manifest["package_version"] == "d1_portable_blender_philippines_v1"
    assert set(manifest["assets"]) == expected_assets
    for relative_path, expected_hash in manifest["assets"].items():
        content = (DEMO_ROOT / relative_path).read_bytes()
        assert hashlib.sha256(content).hexdigest() == expected_hash


def test_d1_is_explicitly_controlled_demo_and_has_complete_request_and_configs() -> None:
    request = _json("request.json")
    gate_config = _json("gate_config.json")
    scoring_config = _json("scoring_config.json")

    assert request["run_mode"] == "full_decision"
    assert request["keyword"] == "portable blender"
    assert request["target_market"] == "PH"
    assert request["data_basis"] == "standard_demo"
    assert request["demo_only"] is True
    assert request["real_time"] is False
    assert request["product_attributes"]["has_battery"] is True

    assert gate_config["config_version"] == "demo_gate_v1"
    assert gate_config["approved"] is True
    assert gate_config["approval_status"] == "approved"
    assert gate_config["demo_only"] is True
    assert set(gate_config["required_modules"]) == {"M03", "M04", "M05", "M06", "M07", "M08"}
    assert gate_config["production_use"] == "prohibited"

    assert scoring_config["config_version"] == "demo_scoring_v1"
    assert scoring_config["approved"] is True
    assert scoring_config["approval_status"] == "approved"
    assert scoring_config["demo_only"] is True
    assert scoring_config["production_use"] == "prohibited"
    assert set(scoring_config["dimensions"]) == {
        "demand",
        "competition",
        "differentiation",
        "profitability",
        "logistics",
        "compliance",
        "inventory",
    }
    assert sum(item["weight"] for item in scoring_config["dimensions"].values()) == 1
    assert set(scoring_config["recommendation_thresholds"]) == {"enter", "pilot", "hold"}
    assert scoring_config["veto_rules"]


def test_d1_inputs_are_linked_to_philippines_and_inventory_is_function_only() -> None:
    with (DEMO_ROOT / "products.csv").open(encoding="utf-8", newline="") as handle:
        products = list(csv.DictReader(handle))
    with (DEMO_ROOT / "reviews.csv").open(encoding="utf-8", newline="") as handle:
        reviews = list(csv.DictReader(handle))
    inventory = _json("inventory.json")

    assert products and {row["market"] for row in products} == {"PH"}
    assert all(row["source_type"] == "demo" and row["real_time"] == "false" for row in products)
    assert reviews and {row["market"] for row in reviews} == {"PH"}
    assert {row["product_id"] for row in reviews} <= {row["product_id"] for row in products}
    assert inventory["basis"] == "standard_demo"
    assert inventory["business_validity"] == "function_only"
    assert inventory["expected"]["inventory_coverage_days"] == "12.00"


def test_expected_results_are_stable_module_goldens_without_report_or_graph_output() -> None:
    expected_root = DEMO_ROOT / "expected"
    expected_modules = {"m03", "m04", "m05", "m06", "m07", "m08"}

    assert {path.stem for path in expected_root.glob("*.json")} == expected_modules
    for path in expected_root.glob("*.json"):
        result = json.loads(path.read_text(encoding="utf-8"))
        assert result["module"] == path.stem.upper()
        assert result["data_basis"] == "standard_demo"
        assert result["real_time"] is False
        assert result["business_validity"] == "function_only"
    assert not (expected_root / "decision_report.json").exists()


def test_d2_covers_ready_degraded_blocked_and_corrupt_input_cases() -> None:
    expected = _json("d2/expected.json")

    assert set(expected["fixtures"]) == {
        "ready_reviews.csv",
        "degraded_reviews_no_links.csv",
        "blocked_reviews_ambiguous_mapping.csv",
        "blocked_inventory_missing_core.json",
        "degraded_inventory_no_on_hand.json",
        "corrupt_csv.csv",
    }
    assert {item["expected_status"] for item in expected["fixtures"].values()} >= {
        "ready",
        "degraded",
        "blocked",
        "input_error",
    }
    assert expected["fixtures"]["blocked_reviews_ambiguous_mapping.csv"]["issue_code"] == (
        "FIELD_MAPPING_REQUIRED"
    )
    assert expected["fixtures"]["blocked_inventory_missing_core.json"]["issue_code"] == (
        "REQUIRED_FIELD_MISSING"
    )
