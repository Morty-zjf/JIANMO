"""Controlled D1 asset runner using existing deterministic module tools."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
    AnalysisRequest,
    ComplianceInput,
    DataBasis,
    DataReadinessResult,
    DataSource,
    Evidence,
    EvidenceStatus,
    LogisticsInput,
    MarketBenchmarkInput,
    ModuleCode,
    ModuleInputHeader,
    ModuleResultHeader,
    MoneyValue,
    PolicyDocument,
    PriceScenario,
    ProductRecord,
    ReadinessStatus,
    ReviewInsightInput,
    TypedValue,
    UnitEconomicsInput,
    ValueOrigin,
    ValueStatus,
)
from cross_border_agent.services.data_preparation import prepare_module_data
from cross_border_agent.services.review_analysis import analyze_reviews
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.compliance_retrieval import retrieve_compliance_evidence
from cross_border_agent.tools.evidence_gate import load_full_gate_config
from cross_border_agent.tools.inventory import calculate_inventory_metrics
from cross_border_agent.tools.logistics import LogisticsDemoRule, assess_logistics_contract
from cross_border_agent.tools.market_benchmark import calculate_market_benchmark
from cross_border_agent.tools.unit_economics import (
    CostItem,
    ExchangeRate,
    calculate_unit_economics_contract,
)

from .nodes import FullModuleRun


class D1FullModuleRunner:
    """Run only D1 assets that have complete deterministic tool inputs."""

    def __init__(
        self,
        request: AnalysisRequest,
        demo_root: Path,
        evaluated_at: datetime,
        store: ArtifactStore,
    ) -> None:
        self._request = request
        self._root = demo_root
        self._evaluated_at = evaluated_at
        self._store = store
        self._technical_demo_sufficient = load_full_gate_config(
            demo_root / "gate_config.json"
        ).technical_demo_sufficient
        self._source = DataSource(
            source_id=uuid5(NAMESPACE_URL, f"{request.task_id}:d1-source"),
            source_name="D1 controlled technical demo",
            source_type="demo",
            official=False,
            real_time=False,
            license_or_permission="controlled_demo",
            retrieved_at=datetime(2026, 8, 4, tzinfo=evaluated_at.tzinfo),
            data_version="d1_portable_blender_philippines_v1",
            market=request.scope.target_market,
        )

    def __call__(self, module: ModuleCode) -> FullModuleRun:
        if module is ModuleCode.M03:
            return self._m03()
        if module is ModuleCode.M04:
            return self._m04()
        if module is ModuleCode.M05:
            return self._m05()
        if module is ModuleCode.M06:
            return self._m06()
        if module is ModuleCode.M07:
            return self._m07()
        if module is ModuleCode.M08:
            return self._m08()
        return FullModuleRun(None, [], [self._source], "blocked")

    def _m03(self) -> FullModuleRun:
        path = self._root / "products.csv"
        evidence = self._evidence(ModuleCode.M03, path)
        readiness = self._readiness(ModuleCode.M03, evidence.evidence_id)
        products = [
            ProductRecord(
                product_id=row["product_id"],
                market=row["market"],
                category=row["category"],
                title=row["title"],
                seller_id=row["seller_id"],
                brand=row["brand"],
                price=MoneyValue(
                    Decimal(row["price"]),
                    row["currency"],
                    ValueStatus.KNOWN,
                    ValueOrigin.STANDARD_DEMO,
                    self._source.source_id,
                ),
                rating=Decimal(row["rating"]),
                review_count=int(row["review_count"]),
                source_ref=self._source.source_id,
                collected_at=datetime.fromisoformat(row["collected_at"]),
            )
            for row in self._csv(path)
        ]
        result = calculate_market_benchmark(
            MarketBenchmarkInput(
                self._header(ModuleCode.M03, readiness.readiness_id, "d1_m03_v1"),
                evidence.evidence_id,
                [],
                ["brand", "seller_id"],
                {"market": self._request.scope.target_market or ""},
            ),
            readiness,
            products,
            DataBasis.STANDARD_DEMO,
            self._evaluated_at,
        )
        result.header = self._technical_header(result.header, [evidence.evidence_id])
        return FullModuleRun(result.header, [evidence], [self._source], "completed")

    def _m05(self) -> FullModuleRun:
        path = self._root / "policies" / "portable_blender_ph_demo.md"
        evidence = self._evidence(ModuleCode.M05, path)
        readiness = self._readiness(ModuleCode.M05, evidence.evidence_id)
        document = PolicyDocument(
            "d1-portable-blender-policy",
            self._request.scope.target_market or "",
            "technical_demo",
            "Controlled portable blender policy fixture",
            "controlled_technical_demo",
            self._evaluated_at.date(),
            self._source.retrieved_at,
            str(path.relative_to(self._root)),
            evidence.content_hash,
            "demo_only",
            self._source.source_id,
            applicable_categories=[self._request.scope.category or ""],
        )
        result, tool_evidence, _ = retrieve_compliance_evidence(
            ComplianceInput(
                self._header(ModuleCode.M05, readiness.readiness_id, "d1_m05_v1"),
                evidence.evidence_id,
                self._request.scope.target_market or "",
                self._request.scope.category or "",
                {},
                [],
                self._evaluated_at.date(),
            ),
            readiness,
            [document],
            DataBasis.STANDARD_DEMO,
            self._evaluated_at,
        )
        result.header = self._technical_header(
            result.header, [item.evidence_id for item in tool_evidence]
        )
        return FullModuleRun(result.header, tool_evidence, [self._source], "completed")

    def _m04(self) -> FullModuleRun:
        path = self._root / "reviews.csv"
        evidence = self._evidence(ModuleCode.M04, path)
        prepared = prepare_module_data(
            store=self._store,
            source=self._source,
            asset_path=path,
            data_kind="reviews",
            module=ModuleCode.M04,
            field_mapping={
                "review_id": "review_id",
                "product_id": "product_id",
                "market": "market",
                "review_text": "review_text",
                "rating": "rating",
                "review_time": "review_time",
            },
            schema_version="d1_reviews_v1",
            validation_config_path=(
                self._root.parent / "configs" / "readiness" / "module_rules.yaml"
            ),
        )
        if prepared.clean_dataset is None or prepared.profile is None:
            return FullModuleRun(None, [evidence], [self._source], "blocked")
        readiness = replace(
            prepared.readiness,
            task_id=self._request.task_id,
            scenario_id=self._request.scenario_id,
        )
        analysis = analyze_reviews(
            store=self._store,
            review_input=ReviewInsightInput(
                self._header(ModuleCode.M04, readiness.readiness_id, "m04_local_poc_v1"),
                prepared.clean_dataset.clean_dataset_id,
                "review_text",
                "rating",
                "m04_local_poc_v1",
                3,
            ),
            clean_dataset=prepared.clean_dataset,
            readiness=readiness,
            profile=prepared.profile,
            config_path=self._root.parent / "configs" / "models.yaml",
        )
        serialized = json.dumps(analysis.insight.to_dict(), ensure_ascii=False, sort_keys=True)
        result_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        header = ModuleResultHeader(
            uuid5(NAMESPACE_URL, f"{self._request.task_id}:m04:{result_hash}"),
            self._request.task_id,
            self._request.scenario_id,
            self._request.request_version,
            ModuleCode.M04,
            self._request.run_mode,
            readiness.status,
            DataBasis.STANDARD_DEMO,
            EvidenceStatus.LIMITED,
            self._evaluated_at,
            result_hash,
        )
        return FullModuleRun(
            self._technical_header(header, [evidence.evidence_id]),
            [evidence],
            [self._source],
            "completed",
            analysis.local_ml_calls,
        )

    def _m06(self) -> FullModuleRun:
        if self._request.candidate_product is None:
            return FullModuleRun(None, [], [self._source], "blocked")
        path = self._root / "logistics_rates.csv"
        evidence = self._evidence(ModuleCode.M06, path)
        row = self._csv(path)[0]
        rule = LogisticsDemoRule(
            row["rule_id"],
            Decimal(row["volumetric_divisor"]),
            Decimal(row["max_weight_kg"]),
            Decimal(row["rate_per_kg"]),
            "Controlled demo only; not carrier coverage.",
        )
        result = assess_logistics_contract(
            LogisticsInput(
                self._header(
                    ModuleCode.M06,
                    uuid5(NAMESPACE_URL, f"{self._request.task_id}:m06"),
                    "d1_m06_v1",
                ),
                self._request.candidate_product,
                evidence.evidence_id,
                evidence.evidence_id,
                None,
            ),
            rule,
            self._evaluated_at,
        )
        return FullModuleRun(
            self._technical_header(result.header, [evidence.evidence_id]),
            [evidence],
            [self._source],
            "completed",
        )

    def _m07(self) -> FullModuleRun:
        path = self._root / "cost_rates.csv"
        evidence = self._evidence(ModuleCode.M07, path)
        price = self._price_scenario()
        if price is None:
            return FullModuleRun(None, [evidence], [self._source], "blocked")
        costs: list[CostItem] = []
        exchange_rates: list[ExchangeRate] = []
        for row in self._csv(path):
            if row["cost_type"] == "exchange_rate":
                exchange_rates.append(
                    ExchangeRate(
                        "USD",
                        "PHP",
                        Decimal(row["amount"]),
                        row["as_of"],
                        "d1_exchange_rate_v1",
                        evidence.evidence_id,
                    )
                )
            else:
                costs.append(
                    CostItem(
                        row["cost_type"],
                        Decimal(row["amount"]),
                        row["currency"],
                        row["required"].lower() == "true",
                        evidence.evidence_id,
                    )
                )
        result = calculate_unit_economics_contract(
            UnitEconomicsInput(
                self._header(
                    ModuleCode.M07,
                    uuid5(NAMESPACE_URL, f"{self._request.task_id}:m07"),
                    "d1_m07_v1",
                ),
                [price],
                evidence.evidence_id,
                price.selling_price.currency or "",
                evidence.evidence_id,
            ),
            costs,
            exchange_rates,
            self._evaluated_at,
        )
        return FullModuleRun(
            self._technical_header(result.header, [evidence.evidence_id]),
            [evidence],
            [self._source],
            "completed",
        )

    def _m08(self) -> FullModuleRun:
        if self._request.candidate_product is None:
            return FullModuleRun(None, [], [self._source], "blocked")
        path = self._root / "inventory.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        evidence = self._evidence(ModuleCode.M08, path)
        from cross_border_agent.schemas import InventoryAnalysisInput, InventoryInputRecord

        def known(name: str) -> TypedValue[Decimal]:
            return TypedValue(
                Decimal(payload[name]),
                ValueStatus.KNOWN,
                ValueOrigin.STANDARD_DEMO,
                self._source.source_id,
            )

        inventory_id = uuid5(NAMESPACE_URL, f"{self._request.task_id}:d1-inventory")
        inventory = InventoryInputRecord(
            inventory_id,
            self._request.candidate_product.candidate_id,
            DataBasis.STANDARD_DEMO,
            known("average_daily_sales"),
            known("demand_stddev"),
            known("lead_time_days"),
            known("service_level"),
            known("on_hand_units"),
            self._source.source_id,
        )
        result = calculate_inventory_metrics(
            InventoryAnalysisInput(
                self._header(
                    ModuleCode.M08,
                    uuid5(NAMESPACE_URL, f"{self._request.task_id}:m08"),
                    payload["config_version"],
                ),
                inventory_id,
                payload["config_version"],
                payload["unit_rounding"],
            ),
            inventory,
            config_path=self._root.parent / "configs" / "formulas" / "inventory_demo.yaml",
            calculated_at=self._evaluated_at,
        )
        return FullModuleRun(
            self._technical_header(result.header, [evidence.evidence_id]),
            [evidence],
            [self._source],
            "completed",
        )

    def _price_scenario(self) -> PriceScenario | None:
        payload = json.loads((self._root / "request.json").read_text(encoding="utf-8"))
        scenario = payload.get("technical_demo_price_scenario")
        if not isinstance(scenario, dict) or scenario.get("basis") != "user_declared":
            return None
        amount, currency = scenario.get("selling_price"), scenario.get("currency")
        if not isinstance(amount, str) or not isinstance(currency, str):
            return None
        return PriceScenario(
            uuid5(NAMESPACE_URL, f"{self._request.task_id}:d1-price"),
            "controlled technical-demo user price",
            MoneyValue(
                Decimal(amount),
                currency,
                ValueStatus.KNOWN,
                ValueOrigin.STANDARD_DEMO,
                self._source.source_id,
            ),
            "user_declared",
        )

    def _technical_header(
        self, header: ModuleResultHeader, evidence_ids: list[UUID]
    ) -> ModuleResultHeader:
        if not self._technical_demo_sufficient:
            return replace(header, evidence_ids=evidence_ids)
        return replace(
            header,
            evidence_status=EvidenceStatus.SUFFICIENT,
            evidence_ids=evidence_ids,
            prohibited_claims=sorted({*header.prohibited_claims, "technical_demo_only"}),
        )

    def _header(
        self, module: ModuleCode, readiness_id: UUID, config_version: str
    ) -> ModuleInputHeader:
        return ModuleInputHeader(
            self._request.task_id,
            self._request.scenario_id,
            self._request.request_version,
            self._request.run_mode,
            module,
            self._request.scope,
            readiness_id,
            config_version,
            self._evaluated_at,
        )

    def _readiness(self, module: ModuleCode, asset_id: UUID) -> DataReadinessResult:
        return DataReadinessResult(
            uuid5(NAMESPACE_URL, f"{self._request.task_id}:{module.value}:d1"),
            self._request.task_id,
            self._request.scenario_id,
            module,
            ReadinessStatus.READY,
            "d1_runner_v1",
            self._evaluated_at,
            [asset_id],
            ["controlled_demo_asset"],
        )

    def _evidence(self, module: ModuleCode, path: Path) -> Evidence:
        content = path.read_bytes()
        return Evidence(
            uuid5(NAMESPACE_URL, f"{self._request.task_id}:{module.value}:{path.name}"),
            self._request.task_id,
            self._request.scenario_id,
            "controlled_demo_asset",
            self._source.source_id,
            str(path.relative_to(self._root)),
            path.name,
            hashlib.sha256(content).hexdigest(),
            module,
            retrieved_at=self._source.retrieved_at,
        )

    @staticmethod
    def _csv(path: Path) -> list[dict[str, str]]:
        with path.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))
