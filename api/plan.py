"""Plan runs for the web app: run the packaged demo, recalculate, load published outputs.

Option A (docs/web_app/SCOPE.md §4): the run-loading and live-adjustment logic is copied
from ``dashboard/scenario_planning_app.py``, ``dashboard/cloud_paths.py`` and
``dashboard/enterprise_views.py``; those files are not imported. Planning itself is done
only by ``src.run_planning``. Nothing here changes a business rule.
"""
from __future__ import annotations

import copy
import json
import tempfile
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

import pandas as pd

from api.settings import REPO_ROOT
from src.run_planning import run_csv_planning

# The extended demo the Streamlit app autoloads (scenario_planning_app.EXTENDED_DEMO_CONFIG) and the
# small one offered next to it on the Data page (scenario_planning_app.DEMO_CONFIG).
DEMO_CONFIG = Path("examples/planning/synthetic_enterprise/config.json")
DEMO_CONFIGS = {"extended": DEMO_CONFIG, "small": Path("examples/planning/synthetic_demo/config.json")}
MAX_CONFIG_BYTES = 64 * 1024
MAX_FIXTURE_BYTES = 2 * 1024 * 1024

DEMAND_SCENARIOS = {"Demand_Surge", "Combined_Stress"}
CAPACITY_SCENARIOS = {"Capacity_Disruption", "Combined_Stress"}
ENTERPRISE_ARTIFACTS = ("line_results", "material_results", "planned_purchase_orders", "past_due_releases",
                        "line_material_kpis", "material_master", "line_master")
INVESTIGATION_EVIDENCE_COLUMNS = {
    "eligibility_ledger": ["Plant_ID", "Product Card Id", "Order_Date", "Gross_Demand",
                           "Qualified_Demand", "Excluded_Demand", "Is_Qualified", "Exclusion_Reason"],
    "weekly_demand": ["Plant_ID", "Product Card Id", "Order_Date", "Qualified_Demand", "Coverage_Status"],
    "demand_coverage": ["Plant_ID", "Product Card Id", "Order_Date", "Coverage_Status"],
    "initial_state": ["Plant_ID", "Product Card Id", "Beginning_Inventory", "Beginning_Backlog"],
    "external_receipts": ["Receipt_ID", "Plant_ID", "Product Card Id", "Order_Date", "External_Receipts_Qty"],
    "workload_factors": ["Product Card Id", "Workload_Factor", "Workload_Unit", "Factor_Version"],
    "capacity_baseline": ["Plant_ID", "Baseline_Workload_Capacity"],
    "validation_result": ["Check_ID", "Message", "Passed", "Rows_Checked"],
}


class PlanError(ValueError):
    """A plan could not be run or loaded; ``code`` is safe to show to the client."""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


@dataclass
class LoadedPlan:
    """A published run held in one browser session."""

    run_dir: Path
    outputs: dict[str, pd.DataFrame]
    manifest: dict[str, Any]
    extra: dict[str, pd.DataFrame] | None
    source: dict[str, Any] | None = None   # base/current config + inputs dir, for recalculation
    cache: dict[str, Any] = field(default_factory=dict)

    @property
    def run_id(self) -> str:
        return self.manifest["Run_ID"]


# ---------------------------------------------------------------- packaged demo config

def load_packaged_config(repository_root: Path = REPO_ROOT, which: str = "extended") -> tuple[Path, dict]:
    """Read only a reviewed packaged demo configuration and its adjacent CSV files."""
    if which not in DEMO_CONFIGS:
        raise PlanError("DEMO_UNAVAILABLE")
    expected = (repository_root.resolve() / DEMO_CONFIGS[which])
    try:
        if expected.is_symlink() or not expected.is_file() or expected.stat().st_size > MAX_CONFIG_BYTES:
            raise PlanError("DEMO_UNAVAILABLE")
        config = json.loads(expected.read_bytes())
        if not isinstance(config, dict) or config.get("data_mode") != "SYNTHETIC_DEMO" \
                or not isinstance(config.get("files"), dict):
            raise PlanError("DEMO_INVALID")
        for entry in config["files"].values():
            name = entry if isinstance(entry, str) else entry.get("path") if isinstance(entry, dict) else None
            if not isinstance(name, str) or not name or Path(name).name != name or not name.endswith(".csv"):
                raise PlanError("DEMO_INVALID")
            file = expected.parent / name
            if (file.is_symlink() or not file.is_file() or file.resolve(strict=True).parent != expected.parent
                    or file.stat().st_size > MAX_FIXTURE_BYTES):
                raise PlanError("DEMO_UNAVAILABLE")
        return expected, config
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise PlanError("DEMO_INVALID") from None


# ---------------------------------------------------------------- live adjustment (copied)

def remember_source(previous: dict | None, config: dict, inputs_dir: Path) -> dict:
    """The first configuration seen for an input folder stays the base of every recalculation."""
    base = previous["base_config"] if previous and previous.get("inputs_dir") == str(inputs_dir) else copy.deepcopy(config)
    return {"base_config": base, "config": copy.deepcopy(config), "inputs_dir": str(inputs_dir)}


def _roles(base: dict) -> dict[str, tuple[bool, bool]]:
    roles = {}
    for definition in base["scenarios"]:
        name = definition["Scenario"]
        demand = name in DEMAND_SCENARIOS or float(definition["Demand_Multiplier"]) != 1
        capacity = name in CAPACITY_SCENARIOS or float(definition["Capacity_Multiplier"]) != 1
        roles[name] = (demand and name != "Baseline", capacity and name != "Baseline")
    return roles


def current_settings(source: dict) -> dict[str, float]:
    """Demand %, capacity % and lost-sales % of the active run."""
    config, roles = source["config"], _roles(source["base_config"])
    standard = [d for d in config["scenarios"] if d["Scenario"] in roles]
    demand = next((d["Demand_Multiplier"] for d in standard if roles[d["Scenario"]][0]), 1.0)
    capacity = next((d["Capacity_Multiplier"] for d in standard if roles[d["Scenario"]][1]), 1.0)
    first = config["scenarios"][0]
    lost = first.get("Lost_Sales_Pct", 100.0 if first.get("Backlog_Policy") == "LOST_SALES" else 0.0)
    return {"demand_pct": round((float(demand) - 1) * 100, 1), "capacity_pct": round((float(capacity) - 1) * 100, 1),
            "lost_pct": float(lost)}


def build_live_config(source: dict, demand_pct: float, capacity_pct: float, lost_pct: float) -> dict:
    """The base configuration with new stress percentages and lost-sales % (Baseline stays 1/1)."""
    if not -50 <= demand_pct <= 100 or not -100 <= capacity_pct <= 0 or not 0 <= lost_pct <= 100:
        raise PlanError("LIVE_RANGE", "demand -50..+100 %, capacity -100..0 %, lost sales 0..100 %")
    config = copy.deepcopy(source["base_config"])
    roles = _roles(source["base_config"])
    for definition in config["scenarios"]:
        demand_role, capacity_role = roles[definition["Scenario"]]
        if demand_role:
            definition["Demand_Multiplier"] = 1 + demand_pct / 100
        if capacity_role:
            definition["Capacity_Multiplier"] = 1 + capacity_pct / 100
            if not definition.get("Disruption_Plants") and capacity_pct != 0:
                raise PlanError("LIVE_NO_PLANTS", "capacity change needs affected plants in the base configuration")
        definition.pop("Backlog_Policy", None)
        definition["Lost_Sales_Pct"] = float(lost_pct)
    for previous in source["config"]["scenarios"]:
        levers = previous.get("Countermeasures")
        base = next((d for d in config["scenarios"] if levers and d["Scenario"] == levers.get("Base_Scenario")), None)
        if base is not None:
            config["scenarios"].append({**copy.deepcopy(base), "Scenario": previous["Scenario"],
                                        "Countermeasures": copy.deepcopy(levers)})
    return config


# ---------------------------------------------------------------- running and loading

def run_config(config: dict, inputs_dir: Path, runtime_root: Path, previous_source: dict | None) -> LoadedPlan:
    """Run a CSV configuration with the engine and load its published outputs."""
    try:
        paths = run_csv_planning(config, inputs_dir=inputs_dir, output_root=runtime_root / "planning_upgrade_runs")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PlanError("PLAN_RUN_FAILED", str(exc)) from exc
    plan = load_run(paths["run_manifest"].parent)
    plan.source = remember_source(previous_source, config, inputs_dir)
    return plan


def run_demo(runtime_root: Path, which: str = "extended") -> LoadedPlan:
    path, config = load_packaged_config(which=which)
    return run_config(config, path.parent, runtime_root, None)


def load_run(run_dir: Path) -> LoadedPlan:
    manifest = json.loads((run_dir / "run_manifest.json").read_text())
    outputs = load_sequential_outputs(run_dir, include_evidence=True)
    return LoadedPlan(run_dir=run_dir, outputs=outputs, manifest=manifest,
                      extra=load_enterprise_outputs(run_dir, manifest))


def new_runtime_root() -> tempfile.TemporaryDirectory:
    """Per-session folder for generated runs; removed when the session object is dropped."""
    return tempfile.TemporaryDirectory(prefix="control_tower_web_")


def load_enterprise_outputs(run_dir: Path, manifest: dict) -> dict[str, pd.DataFrame] | None:
    """Line/material artifacts of a published run, or None for a single-pool run."""
    artifacts = manifest.get("Artifacts", {})
    if "line_results" not in artifacts:
        return None
    outputs = {}
    for name in ENTERPRISE_ARTIFACTS:
        if name not in artifacts:
            continue
        path = (run_dir / artifacts[name]["Path"]).resolve()
        if path.parent != run_dir.resolve() or sha256(path.read_bytes()).hexdigest() != artifacts[name]["SHA256"]:
            raise PlanError("ARTIFACT_MISMATCH", name)
        frame = pd.read_csv(path, dtype={"Plant_ID": str, "Material_ID": str, "Line_ID": str, "Scenario": str,
                                         "Run_ID": str, "Product Card Id": str})
        if not frame.empty and set(frame.Run_ID) != {manifest["Run_ID"]}:
            raise PlanError("ARTIFACT_MISMATCH", name)
        for column in ("Order_Date", "Release_Week", "Arrival_Week", "Need_Week", "Required_Release_Week"):
            if column in frame:
                frame[column] = pd.to_datetime(frame[column])
        outputs[name] = frame
    return outputs


def load_sequential_outputs(output_dir: str | Path, *, include_evidence: bool = False) -> dict[str, pd.DataFrame]:
    """Verify a complete published run and load a consistent sequential_v1 bundle."""
    directory = Path(output_dir).resolve()
    manifest = json.loads((directory / "run_manifest.json").read_text())
    if not isinstance(manifest, dict) or not isinstance(manifest.get("Run_ID"), str) or not manifest["Run_ID"].strip():
        raise PlanError("RUN_INVALID", "manifest Run_ID")
    if (manifest.get("Schema_Version") != "sequential_v1"
            or manifest.get("Execution_Status") != "SUCCEEDED"
            or manifest.get("Validation_Status") != "PASSED"
            or manifest.get("Publication_Status") != "PUBLISHED"):
        raise PlanError("RUN_INVALID", "sequential run is incomplete, failed or unpublished")
    artifacts = manifest.get("Artifacts")
    if not isinstance(artifacts, dict) or any(
            not isinstance(a, dict) or not isinstance(a.get("Path"), str) or not isinstance(a.get("SHA256"), str)
            for a in artifacts.values()):
        raise PlanError("RUN_INVALID", "manifest Artifacts")
    configuration = manifest.get("Configuration")
    if not isinstance(configuration, dict) or not isinstance(configuration.get("scenarios"), list) \
            or not configuration["scenarios"]:
        raise PlanError("RUN_INVALID", "manifest Configuration")
    required = {"eligibility_ledger", "weekly_demand", "demand_coverage", "initial_state",
                "external_receipts", "workload_factors", "capacity_baseline",
                "scenario_snapshot", "capacity_pools", "allocation_result",
                "performance_result", "validation_result"}
    if not required.issubset(artifacts):
        raise PlanError("RUN_INVALID", "manifest lacks required sequential artifacts")
    for name, artifact in artifacts.items():
        path = (directory / artifact["Path"]).resolve()
        if path.parent != directory or not path.is_file() or sha256(path.read_bytes()).hexdigest() != artifact["SHA256"]:
            raise PlanError("ARTIFACT_MISMATCH", name)
    names = {"performance": "performance_result", "allocation": "allocation_result",
             "pools": "capacity_pools", "scenario": "scenario_snapshot"}
    if include_evidence:
        names.update({name: name for name in sorted(required - set(names.values()))})
    identifiers = ["Product Card Id", "Plant_ID", "Scenario", "Run_ID", "Schema_Version",
                   "Product Name", "Factor_Version", "Workload_Unit", "Order Item Id",
                   "Source_Record_ID", "Receipt_ID", "Order Status", "Status", "Quantity_Unit"]
    outputs = {}
    for name, artifact_name in names.items():
        path = directory / artifacts[artifact_name]["Path"]
        header = pd.read_csv(path, nrows=0)
        columns = identifiers + [c for c in header if c.endswith("_Version")]
        frame = pd.read_csv(path, parse_dates=["Order_Date"] if "Order_Date" in header else [],
                            converters={c: str for c in columns})
        if frame.empty and artifact_name != "external_receipts":
            raise PlanError("RUN_INVALID", f"empty artifact {artifact_name}")
        if "Run_ID" not in frame or (not frame.empty and (set(frame.Run_ID) != {manifest["Run_ID"]}
                                                          or set(frame.Schema_Version) != {"sequential_v1"})):
            raise PlanError("RUN_INVALID", f"mixed run identity {artifact_name}")
        if "Order_Date" in frame:
            frame["Order_Date"] = pd.to_datetime(frame.Order_Date, errors="raise")
        if include_evidence and artifact_name in INVESTIGATION_EVIDENCE_COLUMNS:
            missing = set(INVESTIGATION_EVIDENCE_COLUMNS[artifact_name]) - set(frame.columns)
            if missing:
                raise PlanError("RUN_INVALID", f"evidence schema {artifact_name}")
            from src.planning_inputs import numeric
            quantities = [c for c in ["Gross_Demand", "Qualified_Demand", "Excluded_Demand", "Beginning_Inventory",
                                      "Beginning_Backlog", "External_Receipts_Qty", "Workload_Factor",
                                      "Baseline_Workload_Capacity"] if c in frame]
            if artifact_name != "demand_coverage":
                numeric(frame, quantities)
        outputs[name] = frame
    required_metrics = {"Production_Coverage_Rate", "Demand_Fulfillment_Rate", "Ending_Inventory",
                        "Ending_Backlog", "Lost_Sales_Qty"}
    if not required_metrics.issubset(outputs["performance"]):
        raise PlanError("RUN_INVALID", "sequential KPI schema mismatch")
    return outputs
