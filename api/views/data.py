"""Data page for the web app: upload CSVs, map columns, check readiness, run the plan (web SCOPE W3).

Copied from ``dashboard/scenario_planning_app.py`` (``CSV_INPUT_SCHEMAS``, ``CSV_FIELD_ALIASES``,
``_csv_preview``, ``_suggested_column``, ``_suggested_horizon``, ``_build_upload_config``,
``_line_material_upload_errors``, ``_validate_uploaded_config``) and ``dashboard/upload_cleanup.py``
(option A: not imported; ``api/tests/test_w2_parity.py`` compares them). Validation and planning are
done only by ``src.csv_planning_inputs`` and ``src.run_planning``; nothing here changes a business rule.

Uploaded bytes live in the browser session (``session.data['uploads']``) and in the session's temporary
folder once a run starts; both go when the session ends (SCOPE §6: no persistent storage of uploads).
"""
from __future__ import annotations

import json
import math
import shutil
import uuid
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

from api.settings import REPO_ROOT

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_SESSION_BYTES = 40 * 1024 * 1024
UPLOAD_PREFIX = "control_tower_upload_"
TEMPLATES = REPO_ROOT / "examples" / "planning" / "templates"
PROVENANCE = ("USER_PROVIDED", "SYNTHETIC", "SYNTHETIC_EXAMPLE", "DERIVED", "REFERENCE_INPUT")
INTERPRETATIONS = ("USER_PROVIDED_PLAN", "RETROSPECTIVE")

CSV_INPUT_SCHEMAS = {
    "products": ("Products", ["Product_ID", "Product_Name"], ["Quantity_Unit", "Planning_Priority"]),
    "plants": ("Plants", ["Plant_ID"], ["Plant_Name"]),
    "product_plant_mapping": ("Product to plant mapping", ["Product_ID", "Plant_ID"], []),
    "demand": ("Demand", [], ["Product_ID", "Plant_ID", "Week", "Demand_Qty", "Status", "Quantity_Unit",
                              "Order_Line_ID", "Date", "Quantity", "Coverage_Status"]),
    "priorities": ("Optional planning priorities", ["Product_ID", "Planning_Priority"], []),
    "weekly_capacity": ("Weekly capacity", ["Plant_ID", "Week", "Capacity", "Workload_Unit"],
                        ["Capacity_Version", "Factor_Version"]),
    "workload_factors": ("Capacity used per unit", ["Product_ID", "Workload_Factor", "Workload_Unit"],
                         ["Factor_Version", "Quantity_Unit"]),
    "initial_inventory": ("Initial inventory", ["Plant_ID", "Product_ID", "Beginning_Inventory"],
                          ["Week", "Quantity_Unit", "Beginning_Backlog"]),
    "opening_backlog": ("Opening backlog", ["Plant_ID", "Product_ID", "Beginning_Backlog"], ["Quantity_Unit"]),
    "external_receipts": ("External receipts", ["Receipt_ID", "Plant_ID", "Product_ID", "Week", "External_Receipts_Qty"],
                          ["Scenario", "Quantity_Unit"]),
    "lines": ("Production lines", ["Plant_ID", "Line_ID"],
              ["Line_Name", "Weekly_Hours", "Shifts_Per_Day", "Hours_Per_Shift", "Days_Per_Week", "Process", "Workshop"]),
    "line_calendar": ("Line calendar", ["Line_ID", "Week", "Available_Hours"], ["Reason"]),
    "line_products": ("Line products and run rates", ["Line_ID", "Product_ID", "Run_Rate", "Preference"], []),
    "changeovers": ("Changeover times", ["Line_ID", "From_Product_ID", "To_Product_ID", "Changeover_Hours"], ["Reason"]),
    "materials": ("Materials master", ["Material_ID", "Supplier", "Lead_Time_Weeks", "MOQ", "Lot_Size"],
                  ["Material_Name", "Unit", "Material_Class"]),
    "bom": ("Bill of materials", ["Product_ID", "Material_ID", "Qty_Per_Unit", "Scrap_Pct"], []),
    "material_inventory": ("Material inventory", ["Plant_ID", "Material_ID", "On_Hand", "Safety_Stock"], []),
    "open_purchase_orders": ("Open purchase orders", ["PO_ID", "Plant_ID", "Material_ID", "Week", "PO_Qty"], ["Note"]),
}
REQUIRED_UPLOADS = ("products", "plants", "product_plant_mapping", "demand")
LINE_DATASETS = ("lines", "line_calendar", "line_products", "changeovers")
MATERIAL_DATASETS = ("materials", "bom", "material_inventory", "open_purchase_orders")
ENTERPRISE_DATASETS = LINE_DATASETS + MATERIAL_DATASETS
REPLACED_BY_LINES = ("weekly_capacity", "workload_factors")
TEMPLATE_NAMES = ("products", "plants", "product_plant_mapping", "demand", "weekly_capacity", "initial_inventory",
                  "workload_factors", "external_receipts", "opening_backlog", *ENTERPRISE_DATASETS)
CSV_FIELD_ALIASES = {
    "Product_ID": ["sku", "product_id", "Product Card Id", "Product ID"],
    "Product_Name": ["title", "product_name", "Product Name"],
    "Plant_ID": ["site", "plant_id", "Plant ID"],
    "Plant_Name": ["label", "plant_name", "Plant Name"],
    "Quantity_Unit": ["uom", "unit", "quantity_unit"],
    "Planning_Priority": ["rank", "priority", "planning_priority"],
    "Week": ["week_ending", "week_end", "usable_week", "week"],
    "Demand_Qty": ["units", "qty", "demand_qty"],
    "Status": ["state", "status", "Order Status"],
    "Order_Line_ID": ["order_line_id", "Order Item Id", "order_id"],
    "Date": ["order date (DateOrders)", "order_date", "date"],
    "Quantity": ["quantity", "Order Item Quantity", "units"],
    "Capacity": ["available_load", "capacity"],
    "Workload_Unit": ["load_unit", "workload_unit"],
    "Workload_Factor": ["load_per_unit", "workload_factor"],
    "Beginning_Inventory": ["stock", "beginning_inventory"],
    "Beginning_Backlog": ["open_qty", "beginning_backlog"],
    "Receipt_ID": ["event", "receipt", "receipt_id"],
    "External_Receipts_Qty": ["received_units", "qty", "external_receipts_qty"],
    "Line_ID": ["line", "line_id", "Line ID"],
    "Material_ID": ["material", "material_id", "Material ID", "component"],
    "Run_Rate": ["units_per_hour", "run_rate", "rate"],
    "PO_ID": ["po", "po_number", "po_id", "PO Number"],
    "PO_Qty": ["po_qty", "order_qty", "qty"],
    "Qty_Per_Unit": ["qty_per", "usage", "qty_per_unit"],
}


class DataError(ValueError):
    """An upload was refused; ``code`` (and ``params``) word the message."""

    def __init__(self, code: str, **params: Any):
        super().__init__(code)
        self.code = code
        self.params = params


# ---------------------------------------------------------------- schema and previews

def upload_columns(dataset: str, demand_format: str) -> tuple[list[str], list[str]]:
    """Required and optional columns of one upload (demand depends on the chosen format)."""
    if dataset == "demand":
        if demand_format == "WEEKLY":
            return ["Product_ID", "Week", "Demand_Qty"], ["Plant_ID", "Status", "Quantity_Unit", "Coverage_Status"]
        return ["Order_Line_ID", "Product_ID", "Date", "Quantity", "Status"], ["Plant_ID", "Quantity_Unit"]
    _, required, optional = CSV_INPUT_SCHEMAS[dataset]
    return list(required), list(optional)


def mapping_fields(dataset: str, demand_format: str) -> tuple[list[str], list[str]]:
    """Fields offered in the column mapping (``_render_column_mapping`` order)."""
    if dataset == "demand":
        return ((["Product_ID", "Demand_Qty", "Week"], ["Plant_ID", "Status", "Quantity_Unit", "Coverage_Status"])
                if demand_format == "WEEKLY" else
                (["Product_ID", "Order_Line_ID", "Date", "Quantity", "Status"], ["Plant_ID", "Quantity_Unit"]))
    _, required, optional = CSV_INPUT_SCHEMAS[dataset]
    return list(required), list(optional)


def template_columns(dataset: str, demand_format: str) -> list[str]:
    """Columns in the template order, then the rest (``_upload_format_help``)."""
    required, optional = upload_columns(dataset, demand_format)
    template = TEMPLATES / f"{dataset}.csv"
    header: list[str] = []
    if template.exists() and not (dataset == "demand" and demand_format != "WEEKLY"):
        header = template.read_text(encoding="utf-8").splitlines()[0].split(",")
    columns = [c for c in header if c in required + optional]
    return columns + [c for c in required + optional if c not in columns]


def schema(demand_format: str) -> list[dict[str, Any]]:
    out = []
    for dataset, (label, _, _) in CSV_INPUT_SCHEMAS.items():
        required, optional = upload_columns(dataset, demand_format)
        out.append({"id": dataset, "label": label,
                    "group": "required" if dataset in REQUIRED_UPLOADS else "enterprise" if dataset in ENTERPRISE_DATASETS else "optional",
                    "required": required, "optional": optional, "columns": template_columns(dataset, demand_format),
                    "template": dataset in TEMPLATE_NAMES and (TEMPLATES / f"{dataset}.csv").is_file(),
                    "replaced_by_lines": dataset in REPLACED_BY_LINES})
    return out


def csv_preview(name: str, content: bytes) -> tuple[pd.DataFrame | None, str | None]:
    """Read an uploaded CSV for headers and status choices without saving it (``_csv_preview``)."""
    try:
        frame = pd.read_csv(BytesIO(content), dtype=str, keep_default_na=False)
    except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
        return None, f"{name}: could not read CSV: {exc}"
    if frame.columns.duplicated().any():
        return None, f"{name}: duplicate column names are not supported. Rename them before upload."
    if frame.empty:
        return None, f"{name}: CSV has a header but no data rows."
    return frame, None


def suggested_column(canonical: str, columns: list[str]) -> str:
    candidates = [canonical, *CSV_FIELD_ALIASES.get(canonical, [])]
    by_casefold = {column.casefold(): column for column in columns}
    for candidate in candidates:
        if candidate in columns:
            return candidate
        if candidate.casefold() in by_casefold:
            return by_casefold[candidate.casefold()]
    return ""


def suggested_horizon(preview: pd.DataFrame | None, mapping: dict[str, str], demand_format: str,
                      today: date | None = None) -> tuple[date, date]:
    """Suggest a Sunday-ending horizon from the mapped demand dates."""
    today = today or date.today()
    fallback = today + timedelta(days=(6 - today.weekday()) % 7)
    column = mapping.get("Week" if demand_format == "WEEKLY" else "Date")
    if preview is None or not column or column not in preview:
        return fallback, fallback
    dates = pd.to_datetime(preview[column], errors="coerce").dropna()
    if dates.empty:
        return fallback, fallback
    weeks = dates + pd.to_timedelta(6 - dates.dt.weekday, unit="D")
    return weeks.min().date(), weeks.max().date()


def _safe_name(name: str) -> str:
    base = Path(str(name).replace("\\", "/")).name.strip()
    return base[:120] or "upload.csv"


def store_upload(state: dict, dataset: str, name: str, content: bytes) -> dict[str, Any]:
    """Keep one dataset's bytes in the session after the CSV reads cleanly."""
    if dataset not in CSV_INPUT_SCHEMAS:
        raise DataError("DATASET_UNKNOWN")
    if len(content) > MAX_FILE_BYTES:
        raise DataError("FILE_TOO_LARGE", max_mb=MAX_FILE_BYTES // (1024 * 1024))
    uploads = state.setdefault("uploads", {})
    total = sum(len(item["content"]) for key, item in uploads.items() if key != dataset) + len(content)
    if total > MAX_SESSION_BYTES:
        raise DataError("SESSION_TOO_LARGE", max_mb=MAX_SESSION_BYTES // (1024 * 1024))
    name = _safe_name(name)
    preview, error = csv_preview(name, content)
    if error:
        raise DataError("CSV_INVALID", message=error)
    uploads[dataset] = {"name": name, "content": content}
    return upload_info(dataset, name, preview)


def upload_info(dataset: str, name: str, preview: pd.DataFrame) -> dict[str, Any]:
    columns = [str(c) for c in preview.columns]
    return {"dataset": dataset, "name": name, "rows": int(len(preview)), "columns": columns,
            "suggested": {field: suggested_column(field, columns)
                          for fields in (mapping_fields(dataset, "WEEKLY"), mapping_fields(dataset, "ORDER_LINES"))
                          for field in [*fields[0], *fields[1]]}}


def _previews(state: dict) -> dict[str, pd.DataFrame]:
    out = {}
    for dataset, item in (state.get("uploads") or {}).items():
        preview, _ = csv_preview(item["name"], item["content"])
        if preview is not None:
            out[dataset] = preview
    return out


def uploads_view(state: dict) -> list[dict[str, Any]]:
    return [upload_info(dataset, state["uploads"][dataset]["name"], preview)
            for dataset, preview in _previews(state).items()]


def inspect(state: dict, demand_format: str, mappings: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Status values to classify, plant identifiers and the suggested horizon for the current mapping."""
    previews = _previews(state)
    demand = previews.get("demand")
    status = mappings.get("demand", {}).get("Status")
    status_values = sorted(demand[status].astype(str).unique().tolist())[:200] \
        if demand is not None and status and status in demand else []
    plants_frame, plant_column = previews.get("plants"), mappings.get("plants", {}).get("Plant_ID")
    plants = sorted(plants_frame[plant_column].astype(str).unique().tolist())[:500] \
        if plants_frame is not None and plant_column and plant_column in plants_frame else []
    start, end = suggested_horizon(demand, mappings.get("demand", {}), demand_format)
    return {"status_values": status_values, "plants": plants, "horizon": [start.isoformat(), end.isoformat()]}


# ---------------------------------------------------------------- configuration (copied)

def line_material_upload_errors(uploads: dict) -> list[str]:
    """Which line and material files belong together (same rules as the loader, stated before validation)."""
    present = {dataset for dataset in ENTERPRISE_DATASETS if uploads.get(dataset) is not None}
    errors: list[str] = []
    if not present:
        return errors
    label = lambda dataset: CSV_INPUT_SCHEMAS[dataset][0]  # noqa: E731
    if present - {"lines"} and "lines" not in present:
        errors.append("Line and material files need the Production lines file: upload Production lines, "
                      "Line products and run rates, and Changeover times.")
    if "lines" in present:
        errors.extend(f"Production lines need the {label(dataset)} file." for dataset in ("line_products", "changeovers")
                      if dataset not in present)
    material_files = present & set(MATERIAL_DATASETS)
    if material_files:
        errors.extend(f"Material files need the {label(dataset)} file." for dataset in ("materials", "bom", "material_inventory")
                      if dataset not in present)
    return errors


def build_upload_config(*, uploads: dict, mappings: dict, demand_format: str, status_eligibility: dict,
                        already_qualified: bool, source_is_complete: bool, quantity_step: float,
                        assumption_version: str, start_week: date, end_week: date, interpretation: str,
                        surge_pct: float, disruption_pct: float, disrupted_plants: list[str], lost_sales_pct: float,
                        assumptions: dict, provenance: dict) -> tuple[dict, list[str]]:
    """Build the established JSON config shape from the upload form values (``_build_upload_config``)."""
    errors: list[str] = []
    for dataset in ["products", "plants", "product_plant_mapping", "demand"]:
        if uploads.get(dataset) is None:
            errors.append(f"Upload the required {CSV_INPUT_SCHEMAS[dataset][0]} CSV.")
    if start_week > end_week:
        errors.append("Planning start week must be on or before end week.")
    if not math.isfinite(float(surge_pct)) or float(surge_pct) < -100:
        errors.append("Demand change must be -100% or higher.")
    if start_week.weekday() != 6 or end_week.weekday() != 6:
        errors.append("Planning horizon dates must be Sundays (week-ending dates).")
    files = {}
    for dataset, uploaded in uploads.items():
        if uploaded is None:
            continue
        mapping = mappings.get(dataset, {})
        required = CSV_INPUT_SCHEMAS[dataset][1]
        if dataset == "demand":
            required = (["Product_ID", "Demand_Qty", "Week"] if demand_format == "WEEKLY"
                        else ["Product_ID", "Order_Line_ID", "Date", "Quantity", "Status"])
        errors.extend(f"{CSV_INPUT_SCHEMAS[dataset][0]}: map required field {field}."
                      for field in required if field not in mapping)
        if len(set(mapping.values())) != len(mapping):
            errors.append(f"{CSV_INPUT_SCHEMAS[dataset][0]}: a source column is mapped more than once.")
        if mapping:
            files[dataset] = {"path": f"{dataset}.csv", "columns": mapping,
                              "provenance": provenance.get(dataset, "USER_PROVIDED")}

    assumptions_out: dict[str, object] = {}
    capacity_calibration: dict[str, object] | None = None
    if uploads.get("products") is not None:
        if "Quantity_Unit" not in mappings.get("products", {}) and assumptions["quantity_unit"].strip():
            assumptions_out["quantity_unit"] = assumptions["quantity_unit"].strip()
        priority_provided = "Planning_Priority" in mappings.get("products", {}) or uploads.get("priorities") is not None
        if not priority_provided and assumptions["use_priority"]:
            assumptions_out["planning_priority"] = int(assumptions["planning_priority"])
        elif not priority_provided:
            errors.append("Provide Planning_Priority in Products or upload Priorities, or explicitly enable the common priority assumption.")
    lines_mode = uploads.get("lines") is not None
    errors.extend(line_material_upload_errors(uploads))
    if lines_mode:
        pass  # Lines give hours per unit and plant hour pools; factors and capacity must not be supplied.
    elif uploads.get("workload_factors") is None:
        if assumptions["use_factor"] and assumptions["workload_unit"].strip():
            assumptions_out["uniform_workload_factor"] = float(assumptions["uniform_factor"])
            assumptions_out["workload_unit"] = assumptions["workload_unit"].strip()
        else:
            errors.append("Upload capacity used per unit, or explicitly enable one assumed value for all products and its capacity unit.")
    if uploads.get("initial_inventory") is None:
        if assumptions["zero_inventory"]:
            assumptions_out["initial_inventory"] = "ZERO"
        else:
            errors.append("Upload Initial inventory or explicitly assume zero initial inventory.")
    backlog_embedded = uploads.get("initial_inventory") is not None and "Beginning_Backlog" in mappings.get("initial_inventory", {})
    if uploads.get("opening_backlog") is None and not backlog_embedded:
        if assumptions["zero_backlog"]:
            assumptions_out["opening_backlog"] = "ZERO"
        else:
            errors.append("Upload Opening backlog or explicitly assume zero opening backlog.")
    if uploads.get("external_receipts") is None:
        if assumptions["no_receipts"]:
            assumptions_out["external_receipts"] = "NONE"
        else:
            errors.append("Upload External receipts or explicitly declare that no external receipts are modeled.")
    if lines_mode:
        pass
    elif uploads.get("weekly_capacity") is None:
        if assumptions["capacity_calibration"]:
            capacity_calibration = {
                "start_week": start_week.isoformat(), "end_week": end_week.isoformat(),
                "target_utilization": float(assumptions["target_utilization"]),
                "capacity_version": "ui-synthetic-calibration-v1",
            }
        else:
            errors.append("Upload Weekly capacity or explicitly choose synthetic demand-calibrated capacity.")

    config = {
        "data_mode": "USER_DATA", "assumption_version": assumption_version.strip(),
        "planning_interpretation": interpretation,
        "planning_start_week": start_week.isoformat(), "planning_end_week": end_week.isoformat(),
        "quantity_step": float(quantity_step), "allocation_policy": "PRIORITY_NET_UNITS_BACKLOG_FIRST_WITHIN_PRODUCT",
        "demand_format": demand_format, "files": files, "assumptions": assumptions_out,
        "scenarios": [
            {"Scenario": "Baseline", "Demand_Multiplier": 1.0, "Capacity_Multiplier": 1.0,
             "Disruption_Plants": [], "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
            {"Scenario": "Demand_Surge", "Demand_Multiplier": 1 + surge_pct / 100, "Capacity_Multiplier": 1.0,
             "Disruption_Plants": [], "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
            {"Scenario": "Capacity_Disruption", "Demand_Multiplier": 1.0, "Capacity_Multiplier": 1 - disruption_pct / 100,
             "Disruption_Plants": disrupted_plants, "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
            {"Scenario": "Combined_Stress", "Demand_Multiplier": 1 + surge_pct / 100,
             "Capacity_Multiplier": 1 - disruption_pct / 100,
             "Disruption_Plants": disrupted_plants, "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
        ],
    }
    if capacity_calibration is not None:
        config["capacity_calibration"] = capacity_calibration
    if status_eligibility:
        config["status_eligibility"] = status_eligibility
        config["eligibility_version"] = "streamlit-status-map-v1"
    elif demand_format == "WEEKLY" and already_qualified:
        config["qualification_basis"] = "ALREADY_QUALIFIED_INPUT"
    elif demand_format == "ORDER_LINES":
        errors.append("Map and classify every source order status before validating order-line demand.")
    if demand_format == "ORDER_LINES":
        config["source_is_complete"] = source_is_complete
    if not assumption_version.strip():
        errors.append("Provide an assumption version to identify this input and scenario bundle.")
    return config, errors


def blocked_report(errors: list[str]) -> dict:
    return {"Status": "BLOCKED", "Data_Mode": "USER_DATA", "Sources": [], "Assumptions": [],
            "Derived_Values": [], "Unavailable_Capabilities": ["Demand_Qualification", "Workload_Planning",
            "Sequential_Inventory", "Backlog_Planning", "Scenario_Comparison"], "Errors": errors,
            "Warnings": [], "Capabilities": {}}


def configuration_summary(config: dict) -> dict:
    return {
        "Demand_Format": config.get("demand_format"),
        "Qualification_Basis": config.get("qualification_basis", "STATUS_MAPPING"),
        "Status_Eligibility": config.get("status_eligibility", {}),
        "Planning_Horizon": [config.get("planning_start_week"), config.get("planning_end_week")],
        "Planning_Interpretation": config.get("planning_interpretation"),
        "Quantity_Step": config.get("quantity_step"),
        "Assumption_Version": config.get("assumption_version"),
        "Scenarios": config.get("scenarios", []),
    }


def validate_config(config: dict, payloads: dict[str, bytes]) -> dict:
    """Run the canonical intake validator directly against uploaded bytes (``_validate_uploaded_config``)."""
    from src.csv_planning_inputs import InputValidationError, load_csv_planning_inputs

    files = {f"{dataset}.csv": content for dataset, content in payloads.items()}

    def reader(path: Path, encoding: str) -> pd.DataFrame:
        try:
            return pd.read_csv(BytesIO(files[path.name]), dtype=str, keep_default_na=False, encoding=encoding)
        except KeyError as exc:
            raise OSError(f"{path.name}: uploaded file bytes are unavailable") from exc

    try:
        report = load_csv_planning_inputs(config, Path("."), reader=reader).report
    except InputValidationError as exc:
        report = exc.report
    report["Explicit_Configuration"] = configuration_summary(config)
    return report


# ---------------------------------------------------------------- the form

def _number(value: Any, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def check(state: dict, form: dict) -> tuple[dict, dict]:
    """(config, readiness report) for the current uploads and form values; nothing is written."""
    demand_format = form.get("demand_format") if form.get("demand_format") in ("WEEKLY", "ORDER_LINES") else "WEEKLY"
    stored = state.get("uploads") or {}
    previews = _previews(state)
    lines_mode = "lines" in stored
    uploads = {dataset: (True if dataset in previews and not (lines_mode and dataset in REPLACED_BY_LINES) else None)
               for dataset in CSV_INPUT_SCHEMAS}
    mappings: dict[str, dict[str, str]] = {}
    for dataset, mapping in (form.get("mappings") or {}).items():
        if dataset in previews and uploads.get(dataset) and isinstance(mapping, dict):
            columns = set(map(str, previews[dataset].columns))
            mappings[dataset] = {str(k): str(v) for k, v in mapping.items() if v and str(v) in columns}
    try:
        start_week = date.fromisoformat(str(form.get("start_week")))
        end_week = date.fromisoformat(str(form.get("end_week")))
    except ValueError:
        config = {"demand_format": demand_format}
        report = blocked_report(["Planning horizon dates must be Sundays (week-ending dates)."])
        report["Explicit_Configuration"] = configuration_summary(config)
        return config, report
    assumptions = form.get("assumptions") or {}
    defaults = {"quantity_unit": "", "use_priority": False, "planning_priority": 2, "use_factor": False, "uniform_factor": 1.0,
                "workload_unit": "EqWU", "zero_inventory": False, "zero_backlog": False, "no_receipts": False,
                "capacity_calibration": False, "target_utilization": 0.75}
    assumptions = {key: assumptions.get(key, value) for key, value in defaults.items()}
    assumptions["quantity_unit"] = str(assumptions["quantity_unit"])[:40]
    assumptions["workload_unit"] = str(assumptions["workload_unit"])[:40]
    assumptions["planning_priority"] = assumptions["planning_priority"] if assumptions["planning_priority"] in (1, 2, 3) else 2
    assumptions["uniform_factor"] = max(_number(assumptions["uniform_factor"], 1.0), 0.000001)
    assumptions["target_utilization"] = min(max(_number(assumptions["target_utilization"], 0.75), 0.01), 1.0)
    for key in ("use_priority", "use_factor", "zero_inventory", "zero_backlog", "no_receipts", "capacity_calibration"):
        assumptions[key] = bool(assumptions[key]) and not (lines_mode and key in ("use_factor", "capacity_calibration"))
    provenance = {d: v for d, v in (form.get("provenance") or {}).items() if v in PROVENANCE}
    eligibility = {str(k): bool(v) for k, v in (form.get("status_eligibility") or {}).items() if isinstance(v, bool)}
    interpretation = form.get("interpretation") if form.get("interpretation") in INTERPRETATIONS else INTERPRETATIONS[0]
    config, errors = build_upload_config(
        uploads=uploads, mappings=mappings, demand_format=demand_format, status_eligibility=eligibility,
        already_qualified=bool(form.get("already_qualified")), source_is_complete=bool(form.get("source_is_complete")),
        quantity_step=max(_number(form.get("quantity_step"), 0.0), 0.0),
        assumption_version=str(form.get("assumption_version") or "")[:120], start_week=start_week, end_week=end_week,
        interpretation=interpretation, surge_pct=_number(form.get("surge_pct"), 10.0),
        disruption_pct=min(max(_number(form.get("disruption_pct"), 20.0), 0.0), 100.0),
        disrupted_plants=[str(p) for p in (form.get("disrupted_plants") or [])][:500],
        lost_sales_pct=min(max(_number(form.get("lost_sales_pct"), 0.0), 0.0), 100.0),
        assumptions=assumptions, provenance=provenance)
    errors.extend(error for dataset, item in stored.items()
                  for error in [csv_preview(item["name"], item["content"])[1]] if error)
    if demand_format == "ORDER_LINES" and not eligibility:
        errors.append("Map and classify every source order status before validating order-line demand.")
    if errors:
        report = blocked_report(errors)
        report["Explicit_Configuration"] = configuration_summary(config)
    else:
        report = validate_config(config, {d: stored[d]["content"] for d, used in uploads.items() if used})
    return config, report


def write_inputs(state: dict, runtime_root: Path, config: dict) -> Path:
    """Write the uploads and config.json into a new session upload folder; drop the previous one."""
    upload_dir = runtime_root / f"{UPLOAD_PREFIX}{uuid.uuid4().hex[:12]}"
    upload_dir.mkdir(parents=True)
    for dataset in config["files"]:
        (upload_dir / f"{dataset}.csv").write_bytes(state["uploads"][dataset]["content"])
    (upload_dir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    previous = state.get("upload_dir")
    if previous:
        previous = Path(previous)
        if (previous != upload_dir and previous.parent == runtime_root and previous.name.startswith(UPLOAD_PREFIX)
                and previous.is_dir() and not previous.is_symlink()):
            shutil.rmtree(previous, ignore_errors=True)
    state["upload_dir"] = str(upload_dir)
    return upload_dir


def json_safe(value: Any) -> Any:
    """Readiness reports hold numpy values and timestamps; make them JSON-safe."""
    return json.loads(json.dumps(value, default=str))
