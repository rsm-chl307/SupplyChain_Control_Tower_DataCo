"""Closed, local-only contracts for offline Planning tool integration.

This module has no executor, provider client, credential or production route.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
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
        "records": {"type": "array", "maxItems": 4, "items": {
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
            "properties": {"plant_id": {"const": "P1"},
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


def local_tool_definitions(role: str) -> list[dict]:
    """API-facing definitions; each role sees only what local validation allows.

    The Buyer may not read ``capacity_analysis`` (enforced by
    ``validate_local_tool_call``), so the Buyer's advertised ``section`` enum
    omits it and points to ``risk_analysis``. Stage 8 Run 2 (B13/B14): the model
    picked the advertised-but-forbidden section and the answer failed closed.
    """
    if role not in ("PLANNER", "BUYER"):
        raise LocalToolRejected("ROLE_UNSUPPORTED")
    definitions = [spec.response_tool_definition() for spec in _REGISTRY.values() if role in spec.roles]
    if role == "BUYER":
        for definition in definitions:
            if definition["name"] == "read_planning_section":
                definition["parameters"]["properties"]["section"]["enum"] = list(BUYER_SECTIONS)
                definition["description"] += _BUYER_READ_NOTE
    return definitions


def validate_local_tool_call(name: object, arguments: object, *, role: str) -> tuple[LocalToolSpec, dict]:
    """Validate untrusted model arguments before any gateway lookup or execution."""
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
    if not Draft202012Validator(spec.input_schema()).is_valid(parsed):
        raise LocalToolRejected("ARGUMENTS_SCHEMA_INVALID")
    if role == "BUYER" and parsed.get("section") == "capacity_analysis":
        raise LocalToolRejected("ROLE_FORBIDDEN")
    return spec, parsed


def validate_local_tool_result(spec: LocalToolSpec, result: object) -> dict:
    if type(spec) is not LocalToolSpec or type(result) is not dict:
        raise LocalToolRejected("RESULT_INVALID")
    if (not Draft202012Validator(spec.output_schema()).is_valid(result)
            or result.get("tool_name") != spec.name
            or not result.get("records")
            or len(canonical_bytes(result)) > 16_384):
        raise LocalToolRejected("RESULT_INVALID")
    return result
