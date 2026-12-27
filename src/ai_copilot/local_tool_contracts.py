"""Closed, local-only contracts for offline Planning tool integration.

This module has no executor, provider client, credential or production route.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from types import MappingProxyType

from jsonschema import Draft202012Validator

from src.ai_brief.contract import canonical_bytes


class LocalToolRejected(ValueError):
    """Stable, sanitized local tool rejection without source or argument values."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


SECTIONS = ("planning_summary", "inventory_analysis", "capacity_analysis",
            "service_analysis", "risk_analysis")
# Coverage redesign Q4 (Owner decision 2026-12-08): the Copilot (v2 Cloud path) may read every Brief section.
# The Stage 6 rehearsal keeps SECTIONS.
COPILOT_SECTIONS = SECTIONS + ("root_cause_evidence", "scenario_comparison", "data_quality",
                               "system_limitations")
# Q12 (Owner decision 2026-12-08, option A chosen 2026-12-10): on the Copilot path the Buyer has the
# Planner's permissions (all sections, inspect_synthetic_scenario, what-if). The role only changes the
# suggested questions in the UI. The Stage 6 rehearsal keeps the Stage 4 allowlist.
SCENARIOS = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")


@dataclass(frozen=True)
class LocalToolSpec:
    name: str
    description: str
    input_schema_bytes: bytes
    output_schema_bytes: bytes
    roles: tuple[str, ...]

    def input_schema(self) -> dict:
        return json.loads(self.input_schema_bytes)

    def output_schema(self) -> dict:
        return json.loads(self.output_schema_bytes)

    def response_tool_definition(self) -> dict:
        """Responses API-compatible definition; caller gets a fresh copy."""
        parameters = self.input_schema()
        for field in parameters["properties"].values():
            field.pop("minimum", None)
            field.pop("maximum", None)
            field.pop("maxLength", None)  # Enforced in code (validate_local_tool_call).
        return {"type": "function", "name": self.name, "description": self.description,
                "strict": True, "parameters": parameters}


def _input(properties: dict) -> bytes:
    return canonical_bytes({"type": "object", "properties": properties,
                            "required": list(properties), "additionalProperties": False})


_OUTPUT = canonical_bytes({
    "type": "object",
    "properties": {
        "tool_name": {"type": "string"}, "run_id": {"type": "string"},
        "scenario_id": {"type": "string"}, "context_id": {"type": "string"},
        "section": {"type": "string", "enum": list(COPILOT_SECTIONS)},
        # Q4: the backend filters applied to the section (only present when a filter was given).
        "filters": {"type": "object", "additionalProperties": False, "minProperties": 1,
                    "properties": {"product_id": {"type": "string"}, "plant_id": {"type": "string"},
                                   "week": {"type": "string"}}},
        # C1: how the Copilot gateway bounded the read (Copilot profile only).
        "selection": {"type": "object", "additionalProperties": False,
                      "required": ["matched_rows", "returned_rows", "sort_by", "sort_order"],
                      "properties": {"matched_rows": {"type": "integer", "minimum": 1},
                                     "returned_rows": {"type": "integer", "minimum": 1},
                                     "sort_by": {"type": ["string", "null"]},
                                     "sort_order": {"type": ["string", "null"], "enum": ["asc", "desc", None]}}},
        "records": {"type": "array", "maxItems": 64, "items": {  # profile bound enforced by the gateway
            "type": "object", "properties": {
                "kind": {"type": "string"},
                "source_ref": {"type": "string", "pattern": "^s[1-9][0-9]*$"},
                "values": {"type": "object"}},
            "required": ["kind", "source_ref", "values"],
            "additionalProperties": False}},
    },
    "required": ["tool_name", "run_id", "scenario_id", "context_id", "section", "records"],
    "additionalProperties": False,
})

_SIM_OUTPUT = canonical_bytes({
    "type": "object", "additionalProperties": False,
    "properties": {
        "tool_name": {"const": "simulate_synthetic_what_if"},
        "run_id": {"type": "string"}, "scenario_id": {"const": "Stage6_WhatIf"},
        "context_id": {"type": "string"}, "section": {"const": "simulated_scenario"},
        "data_status": {"const": "SIMULATED_NOT_PUBLISHED"},
        "simulation_inputs": {"type": "object", "additionalProperties": False,
            "properties": {"plant_id": {"type": "string", "pattern": "^(P1|PLT-[1-9][0-9]*)$"},
                "demand_multiplier": {"type": "number"},
                "capacity_multiplier": {"type": "number"}},
            "required": ["plant_id", "demand_multiplier", "capacity_multiplier"]},
        "source_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        # Stage 8 P2-1: s1 simulated KPIs, then Baseline KPIs, engine deltas, the binding
        # plant-week and the most affected product (all from the same engine run).
        # Copilot (2026-12-10): PLANT_IMPACT records follow, one per plant (s6, s7, ...).
        # Copilot (2026-12-12, item B): then PRODUCT_SHORTFALL records, one per product short in-week.
        "records": {"type": "array", "minItems": 1, "maxItems": 64,
            "prefixItems": [{"properties": {"kind": {"const": kind}, "source_ref": {"const": ref}}}
                            for kind, ref in (("SIMULATED_SCENARIO_KPI", "s1"), ("BASELINE_KPI", "s2"),
                                              ("KPI_DELTA", "s3"), ("PLANT_WEEK_CONSTRAINT", "s4"),
                                              ("PRODUCT_IMPACT", "s5"))],
            "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"kind": {"type": "string"},
                "source_ref": {"type": "string", "pattern": "^s[1-9][0-9]?$"}, "values": {"type": "object"}},
            "required": ["kind", "source_ref", "values"]}},
    },
    "required": ["tool_name", "run_id", "scenario_id", "context_id", "section",
                 "data_status", "simulation_inputs", "source_sha256", "records"],
})


_REGISTRY = MappingProxyType({
    "read_planning_section": LocalToolSpec(
        "read_planning_section", ("Read one section of the active scenario's issued synthetic Planning Brief. Use this for "
         "authoritative facts about the active scenario; no calculation or write."),
        _input({"section": {"type": "string", "enum": list(SECTIONS)}}),
        _OUTPUT, ("PLANNER", "BUYER")),
    "inspect_synthetic_scenario": LocalToolSpec(
        "inspect_synthetic_scenario", ("Inspect a different, already published scenario in the same disposable synthetic "
         "Planning Run for comparison. For the active scenario use read_planning_section."),
        _input({"scenario": {"type": "string", "enum": list(SCENARIOS)},
                "section": {"type": "string", "enum": list(SECTIONS)}}),
        _OUTPUT, ("PLANNER",)),
    "simulate_synthetic_what_if": LocalToolSpec(
        "simulate_synthetic_what_if", ("Simulate new demand and capacity multipliers in memory with the approved Planning "
         "Engine, only when the user asks for a what-if; never publish results."),
        _input({"plant_id": {"type": "string", "enum": ["P1"]},
                "demand_multiplier": {"type": "number", "minimum": 1.0, "maximum": 1.2},
                "capacity_multiplier": {"type": "number", "minimum": 0.8, "maximum": 1.0}}),
        _SIM_OUTPUT, ("PLANNER",)),
})

for _spec in _REGISTRY.values():
    Draft202012Validator.check_schema(_spec.input_schema())
    Draft202012Validator.check_schema(_spec.output_schema())


# --- Coverage redesign Q4 (Owner decision 2026-12-08): all sections and backend filters -------------
# Optional product_id, plant_id and week narrow a section to matching rows; the gateway applies them.
# The API definition (strict mode) lists them as required and nullable; null means "no filter".
FILTER_FIELDS = ("product_id", "plant_id", "week")
_FILTER_TEXT = {"type": ["string", "null"], "maxLength": 64}
_FILTER_DESCRIPTION = (" Optional filters (null for none): product_id is a product code such as PRD-3 or the exact "
                       "Product_Name; plant_id is a plant code such as PLT-1; week is an Order_Date such as "
                       "2017-01-08. A filter keeps only the section rows that have that product, plant or week; "
                       "it never adds rows the section does not hold.")
# C1 (Owner decision 2026-12-10): the Copilot Brief holds every row; one read returns a bounded subset, optionally
# sorted by code. sort_by names a field of the section's rows; limit is 1..64 (default: the section's usual rows).
SELECT_FIELDS = ("sort_by", "sort_order", "limit")
MAX_READ_ROWS = 64
_SELECT_PROPERTIES = {"sort_by": {"type": ["string", "null"], "maxLength": 64},
                      "sort_order": {"type": ["string", "null"], "enum": ["asc", "desc", None]},
                      # Out-of-range limits fall back to the gateway default or MAX_READ_ROWS instead of
                      # failing the question (live evaluation 2026-12-10).
                      "limit": {"type": ["integer", "null"]}}
_SELECT_DESCRIPTION = (" The section holds every row of the plan; one read returns at most `limit` rows (default about "
                       "24-64, at most 64) and reports matched_rows and returned_rows. For a ranking, a minimum or a "
                       "maximum, set sort_by to the field (for example Ending_Backlog, Unmet_Workload, "
                       "Capacity_Utilization, Demand_Fulfillment_Rate, Lost_Sales_Qty) and sort_order asc or desc: code "
                       "sorts the section's detail rows (summary rows are left out) before the limit, so the first "
                       "rows are the true extremes. Use filters to read one product, plant or week completely. In "
                       "capacity_analysis, Capacity_Utilization is the per-plant horizon total (one row per plant); "
                       "for weeks use Plant_Week_Capacity_Utilization or Unmet_Workload, which rank plant-week rows.")
_COPILOT_SECTION_NOTE = (" Where data is (re-run follow-up 2026-12-10): planning_summary = scenario totals, "
                         "configuration and product_plant rows (which plant makes each product, name, priority); "
                         "service_analysis = the scenario total (with Peak_Weekly_Backlog and Peak_Backlog_Week_Dates, "
                         "the highest total backlog and its week), one service_plant row per plant (fill rates, demand, "
                         "shortfall, inventory and backlog of that plant) and one service_week row per week (fulfillment rate, "
                         "demand, delivered, In_Week_Fill_Rate, Current_Demand_Unfulfilled_Qty (demand not delivered on time, in its "
                         "week), and the week's total Ending_Inventory and Ending_Backlog, so use it for "
                         "weekly trends of inventory or backlog); inventory_analysis = one product_week row per "
                         "product and week (Scenario_Qualified_Demand, Fulfilled_Current_Qty delivered in the week, "
                         "Current_Unfulfilled_Qty short in the week, Internal_Production_Qty produced, Fulfilled_Backlog_Qty, Ending_Inventory, "
                         "Ending_Backlog, Allocated_Workload, Allocation_Order within the plant-week): filter "
                         "product_id and week for one product's week, or product_id alone for its weekly history; "
                         "risk_analysis = first a risk_overview row (counts of products by category, with zero ending "
                         "inventory, with backlog or shortfall, and total ending inventory and backlog: use these "
                         "values for a count or a total over all products, never add up or count rows yourself), "
                         "then one risk_detail row per product (its plant, priority and risk rank, demand, Demand_Fulfillment_Rate, "
                         "In_Week_Fill_Rate, Current_Demand_Unfulfilled_Qty, Opening_Inventory_Qty and "
                         "Opening_Backlog_Qty at the plan start, Ending_Inventory, backlog, and its timeline: "
                         "First_Shortfall_Week and First_Shortfall_Qty (first week with demand not delivered in its "
                         "week), Last_Shortfall_Week, Shortfall_Weeks, First_Zero_Inventory_Week, "
                         "Zero_Inventory_Weeks and Inventory_Recovery_Week (first later week with stock above zero); "
                         "a null week means it never happens; Baseline_Risk_Category and "
                         "Unfulfilled_Change_From_Baseline compare the product with Baseline: sort by the latter to "
                         "find which products cause a scenario's drop; Plant_Capacity_Change_Rate is the capacity "
                         "change of the product's plant vs Baseline, -0.2 = cut by 20%: name it as the cause) and driver "
                         "rows per product and plant-week (Product_Allocated_Workload: which products used a "
                         "plant-week's capacity; filter plant_id and week); capacity_analysis = plant totals "
                         "(with complete lists of bottleneck, peak and lowest weeks) and plant_week rows. A week number such as 'week 6' counts plan weeks from the first week of "
                         "planning_summary's planning_start_week; state the date you use. Fill rate (Owner decision "
                         "2026-12-11): In_Week_Fill_Rate is the usual fill rate (delivered in the same week); "
                         "Demand_Fulfillment_Rate also counts later backlog deliveries; for fill rate cite "
                         "In_Week_Fill_Rate and also give Demand_Fulfillment_Rate with the difference. Units: EA fields are "
                         "units (件); EqWU fields (capacity used, capacity shortfall, capacity) are capacity units, never units or "
                         "pieces: write capacity units (EqWU), in Chinese 產能單位（EqWU）. Before saying a value is not available, check this map: many values are a field "
                         "here or one simple calculation on cited fields."
                         " Sections: root_cause_evidence holds the investigation rows for a selected product, plant "
                         "and week (empty when none was selected); scenario_comparison holds the comparison between "
                         "scenarios when one was prepared; data_quality holds input checks; system_limitations "
                         "holds the plan's assumptions, warnings and limitations.")
_PRODUCT_TEXT = re.compile(r"[^\x00-\x1f]{1,64}")
_PLANT = re.compile(r"PLT-[1-9][0-9]*|P1")
_WEEK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_SORT_FIELD = re.compile(r"[A-Za-z][A-Za-z0-9_ ]{0,63}")


def _copilot_input(name: str) -> bytes:
    properties = {"section": {"type": "string", "enum": list(COPILOT_SECTIONS)}}
    if name == "inspect_synthetic_scenario":
        properties = {"scenario": {"type": "string", "enum": list(SCENARIOS)}, **properties}
    properties.update({field: dict(_FILTER_TEXT) for field in FILTER_FIELDS})
    properties.update({field: dict(schema) for field, schema in _SELECT_PROPERTIES.items()})
    return canonical_bytes({"type": "object", "properties": properties, "required": list(properties),
                            "additionalProperties": False})


def _copilot_spec(spec: LocalToolSpec) -> LocalToolSpec:
    """The Copilot form of a spec: both roles (Q12); section tools get all sections and filters (Q4)."""
    if spec.name not in ("read_planning_section", "inspect_synthetic_scenario"):
        return LocalToolSpec(spec.name, spec.description, spec.input_schema_bytes, spec.output_schema_bytes,
                             ("PLANNER", "BUYER"))
    description = spec.description + _COPILOT_SECTION_NOTE + _FILTER_DESCRIPTION + _SELECT_DESCRIPTION
    if spec.name == "read_planning_section":
        description += _BUYER_ROUTING_NOTE
    return LocalToolSpec(spec.name, description, _copilot_input(spec.name), spec.output_schema_bytes,
                         ("PLANNER", "BUYER"))


def tool_selection(arguments: dict) -> dict:
    """C1: sort_by, sort_order and limit of validated arguments (None when not given)."""
    return {field: arguments.get(field) for field in SELECT_FIELDS}


def tool_filters(arguments: dict) -> dict:
    """The non-null filters of validated arguments, in a fixed order."""
    return {field: arguments[field] for field in FILTER_FIELDS if arguments.get(field) is not None}


BUYER_SECTIONS = tuple(x for x in SECTIONS if x != "capacity_analysis")
# D3 (Stage 8, 2026-12-02): routing hints for purchasing questions.
_BUYER_ROUTING_NOTE = (" For purchasing questions (stock to chase, shortages, what to expedite) read "
                       "inventory_analysis or risk_analysis; for service level read service_analysis; "
                       "for an overall summary read planning_summary.")
_BUYER_READ_NOTE = (" For the Buyer role, capacity_analysis is not available; capacity-shortage "
                    "flags are reported in risk_analysis." + _BUYER_ROUTING_NOTE)



# Owner decision 2026-12-05: for the Copilot record profile the what-if may use any plant of the current plan
# (PLT-n aliases, mapped to the raw plant in the tool description) and wider bounds. The compact profile keeps
# the Stage 6 definition (P1, demand 1.0-1.2, capacity 0.8-1.0).
WHATIF_DEMAND_BOUNDS = (0.0, 1.5)
WHATIF_CAPACITY_BOUNDS = (0.0, 1.0)
_PLANT_MAP = re.compile(r" Plant codes: ((?:PLT-[1-9][0-9]* is plant [^;.]{1,64}; )*PLT-[1-9][0-9]* is plant [^;.]{1,64})\.$")


def _whatif_spec(plants: tuple[tuple[str, str], ...]) -> LocalToolSpec:
    """What-if spec for one plan: ``plants`` are (alias, raw plant ID) pairs in alias order."""
    if (not plants or len({a for a, _ in plants}) != len(plants)
            or any(not re.fullmatch(r"PLT-[1-9][0-9]*", a) or not re.fullmatch(r"[^;.]{1,64}", r)
                   for a, r in plants)):
        raise LocalToolRejected("PLANTS_INVALID")
    base = _REGISTRY["simulate_synthetic_what_if"]
    mapping = "; ".join(f"{alias} is plant {raw}" for alias, raw in plants)
    description = (base.description + " demand_multiplier 0.0 to 1.5 (1.0 = unchanged, 0.8 = demand down 20 %) "
                   "applies to every product at every plant; capacity_multiplier 0.0 to 1.0 applies to the chosen "
                   "plant only. For a demand-only change use any plant with capacity_multiplier 1.0; for demand and "
                   "one plant's capacity together set both in one call. Use it for any hypothetical demand or "
                   "capacity change the user describes ('if demand rises 20 %', 'sales expects +15 % next month', "
                   "'can we cope'): the result replays the plan's weeks with the change; it is a simulation, not a "
                   "forecast. The result also lists PRODUCT_SHORTFALL records, one per product with demand not "
                   "delivered in its week in the what-if or Baseline, earliest first shortfall first: use them for "
                   "which products run short first and by how much (Newly_Short is true when the product is not "
                   "short in Baseline); PRODUCT_NO_SHORTFALL records list the products that stay on time. "
                   "Ending_Inventory is in the KPI records and per product; Bottleneck_Week_Dates in PLANT_IMPACT "
                   "lists every bottleneck week of a plant." + " Plant codes: " + mapping + ".")
    schema = _input({"plant_id": {"type": "string", "enum": [alias for alias, _ in plants]},
                     "demand_multiplier": {"type": "number", "minimum": WHATIF_DEMAND_BOUNDS[0],
                                           "maximum": WHATIF_DEMAND_BOUNDS[1]},
                     "capacity_multiplier": {"type": "number", "minimum": WHATIF_CAPACITY_BOUNDS[0],
                                             "maximum": WHATIF_CAPACITY_BOUNDS[1]}})
    return LocalToolSpec(base.name, description, schema, base.output_schema_bytes, base.roles)


def plants_from_tools(tools: object) -> tuple[tuple[str, str], ...] | None:
    """Recover the plan's what-if plants from a request's own tool list (None = Stage 6 definition)."""
    for tool in tools if isinstance(tools, list) else []:
        if isinstance(tool, dict) and tool.get("name") == "simulate_synthetic_what_if":
            match = _PLANT_MAP.search(str(tool.get("description", "")))
            if match is None:
                return None
            return tuple(tuple(part.split(" is plant ", 1)) for part in match.group(1).split("; "))
    return None


def _spec_for(name: str, plants) -> LocalToolSpec:
    spec = _REGISTRY[name]
    return _whatif_spec(plants) if plants is not None and name == "simulate_synthetic_what_if" else spec


def local_tool_definitions(role: str, plants: tuple[tuple[str, str], ...] | None = None, *,
                           copilot: bool = False) -> list[dict]:
    """API-facing definitions; each role sees only what local validation allows.

    The Buyer may not read ``capacity_analysis`` (enforced by
    ``validate_local_tool_call``), so the Buyer's advertised ``section`` enum
    omits it and points to ``risk_analysis``. Stage 8 Run 2 (B13/B14): the model
    picked the advertised-but-forbidden section and the answer failed closed.
    """
    if role not in ("PLANNER", "BUYER"):
        raise LocalToolRejected("ROLE_UNSUPPORTED")
    if copilot:
        # Coverage redesign Q4 (all sections, filters) and Q12 (same tools for both roles).
        return [_copilot_spec(_spec_for(spec.name, plants)).response_tool_definition()
                for spec in _REGISTRY.values()]
    definitions = [_spec_for(spec.name, plants).response_tool_definition()
                   for spec in _REGISTRY.values() if role in spec.roles]
    if role == "BUYER":
        for definition in definitions:
            if definition["name"] == "read_planning_section":
                definition["parameters"]["properties"]["section"]["enum"] = list(BUYER_SECTIONS)
                definition["description"] += _BUYER_READ_NOTE
    return definitions


def validate_local_tool_call(name: object, arguments: object, *, role: str,
                             plants: tuple[tuple[str, str], ...] | None = None,
                             copilot: bool = False) -> tuple[LocalToolSpec, dict]:
    """Validate untrusted model arguments before any gateway lookup or execution.

    A what-if call naming a PLT-n plant is checked against the Copilot bounds; with ``plants`` the alias must
    also belong to the plan. A P1 call keeps the Stage 6 definition.
    """
    if role not in ("PLANNER", "BUYER"):
        raise LocalToolRejected("ROLE_UNSUPPORTED")
    if type(name) is not str or name not in _REGISTRY:
        raise LocalToolRejected("TOOL_UNKNOWN")
    spec = _REGISTRY[name]
    if role not in spec.roles and not copilot:
        raise LocalToolRejected("ROLE_FORBIDDEN")
    if type(arguments) is not str or len(arguments.encode("utf-8")) > 2048:
        raise LocalToolRejected("ARGUMENTS_INVALID")
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate")
                result[key] = value
            return result
        parsed = json.loads(arguments, object_pairs_hook=unique)
    except (ValueError, UnicodeDecodeError):
        raise LocalToolRejected("ARGUMENTS_INVALID") from None
    if (spec.name == "simulate_synthetic_what_if" and isinstance(parsed, dict)
            and isinstance(parsed.get("plant_id"), str) and re.fullmatch(r"PLT-[1-9][0-9]*", parsed["plant_id"])):
        spec = _whatif_spec(plants if plants is not None else ((parsed["plant_id"], "plan plant"),))
    if copilot:
        spec = _copilot_spec(spec)
        if (spec.name in ("read_planning_section", "inspect_synthetic_scenario") and isinstance(parsed, dict)
                and isinstance(parsed.get("section"), str)):
            # Stage 6-style calls without filters stay valid: a missing filter is the same as null.
            parsed = {**{field: None for field in FILTER_FIELDS + SELECT_FIELDS}, **parsed}
    if not Draft202012Validator(spec.input_schema()).is_valid(parsed):
        raise LocalToolRejected("ARGUMENTS_SCHEMA_INVALID")
    if role == "BUYER" and parsed.get("section") == "capacity_analysis" and not copilot:
        raise LocalToolRejected("ROLE_FORBIDDEN")
    if copilot and "product_id" in parsed:
        if ((parsed["product_id"] is not None and not _PRODUCT_TEXT.fullmatch(parsed["product_id"]))
                or (parsed["plant_id"] is not None and not _PLANT.fullmatch(parsed["plant_id"]))
                or (parsed["week"] is not None and not _WEEK.fullmatch(parsed["week"]))):
            # sort_order without sort_by is ignored and an unknown sort_by returns NOT_AVAILABLE
            # SORT_FIELD_UNAVAILABLE (gateway), so neither fails the question (RB11.1, 2026-12-10).
            raise LocalToolRejected("ARGUMENTS_SCHEMA_INVALID")
    return spec, parsed


# Owner decision 2026-12-05: one Copilot-profile section (largest about 27 KB on the extended demo) must fit;
# the explanation request (about 5 KB selection + result) stays below the 64,000-byte tool input. Was 16,384.
TOOL_RESULT_MAX_BYTES = 40_960


def validate_local_tool_result(spec: LocalToolSpec, result: object) -> dict:
    if type(spec) is not LocalToolSpec or type(result) is not dict:
        raise LocalToolRejected("RESULT_INVALID")
    if (not Draft202012Validator(spec.output_schema()).is_valid(result)
            or result.get("tool_name") != spec.name
            or not result.get("records")
            or len(canonical_bytes(result)) > TOOL_RESULT_MAX_BYTES):
        raise LocalToolRejected("RESULT_INVALID")
    return result
