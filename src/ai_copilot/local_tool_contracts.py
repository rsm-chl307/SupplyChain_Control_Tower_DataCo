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
        "section": {"type": "string", "enum": list(SECTIONS)},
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
        "records": {"type": "array", "minItems": 1, "maxItems": 5,
            "prefixItems": [{"properties": {"kind": {"const": kind}, "source_ref": {"const": ref}}}
                            for kind, ref in (("SIMULATED_SCENARIO_KPI", "s1"), ("BASELINE_KPI", "s2"),
                                              ("KPI_DELTA", "s3"), ("PLANT_WEEK_CONSTRAINT", "s4"),
                                              ("PRODUCT_IMPACT", "s5"))],
            "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"kind": {"type": "string"},
                "source_ref": {"type": "string", "pattern": "^s[1-5]$"}, "values": {"type": "object"}},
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


BUYER_SECTIONS = tuple(x for x in SECTIONS if x != "capacity_analysis")
_BUYER_READ_NOTE = (" For the Buyer role, capacity_analysis is not available; capacity-shortage "
                    "flags are reported in risk_analysis."
                    # D3 (Stage 8, 2026-12-02): routing hints for purchasing questions.
                    " For purchasing questions (stock to chase, shortages, what to expedite) read "
                    "inventory_analysis or risk_analysis; for service level read service_analysis; "
                    "for an overall summary read planning_summary.")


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
    description = (base.description + " demand_multiplier 0.0 to 1.5 (1.0 = unchanged, 0.8 = demand down 20 %); "
                   "capacity_multiplier 0.0 to 1.0 for the chosen plant." + " Plant codes: " + mapping + ".")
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


def local_tool_definitions(role: str, plants: tuple[tuple[str, str], ...] | None = None) -> list[dict]:
    """API-facing definitions; each role sees only what local validation allows.

    The Buyer may not read ``capacity_analysis`` (enforced by
    ``validate_local_tool_call``), so the Buyer's advertised ``section`` enum
    omits it and points to ``risk_analysis``. Stage 8 Run 2 (B13/B14): the model
    picked the advertised-but-forbidden section and the answer failed closed.
    """
    if role not in ("PLANNER", "BUYER"):
        raise LocalToolRejected("ROLE_UNSUPPORTED")
    definitions = [_spec_for(spec.name, plants).response_tool_definition()
                   for spec in _REGISTRY.values() if role in spec.roles]
    if role == "BUYER":
        for definition in definitions:
            if definition["name"] == "read_planning_section":
                definition["parameters"]["properties"]["section"]["enum"] = list(BUYER_SECTIONS)
                definition["description"] += _BUYER_READ_NOTE
    return definitions


def validate_local_tool_call(name: object, arguments: object, *, role: str,
                             plants: tuple[tuple[str, str], ...] | None = None) -> tuple[LocalToolSpec, dict]:
    """Validate untrusted model arguments before any gateway lookup or execution.

    A what-if call naming a PLT-n plant is checked against the Copilot bounds; with ``plants`` the alias must
    also belong to the plan. A P1 call keeps the Stage 6 definition.
    """
    if role not in ("PLANNER", "BUYER"):
        raise LocalToolRejected("ROLE_UNSUPPORTED")
    if type(name) is not str or name not in _REGISTRY:
        raise LocalToolRejected("TOOL_UNKNOWN")
    spec = _REGISTRY[name]
    if role not in spec.roles:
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
    if not Draft202012Validator(spec.input_schema()).is_valid(parsed):
        raise LocalToolRejected("ARGUMENTS_SCHEMA_INVALID")
    if role == "BUYER" and parsed.get("section") == "capacity_analysis":
        raise LocalToolRejected("ROLE_FORBIDDEN")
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
