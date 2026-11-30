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
        return {"type": "function", "name": self.name, "description": self.description,
                "strict": True, "parameters": self.input_schema()}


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


_REGISTRY = MappingProxyType({
    "read_planning_section": LocalToolSpec(
        "read_planning_section", "Read a bounded section of an issued synthetic Planning Brief; no calculation or write.",
        _input({"section": {"type": "string", "enum": list(SECTIONS)}}),
        _OUTPUT, ("PLANNER", "BUYER")),
    "inspect_synthetic_scenario": LocalToolSpec(
        "inspect_synthetic_scenario", "Inspect an already published scenario in the same disposable synthetic Planning Run.",
        _input({"scenario": {"type": "string", "enum": list(SCENARIOS)},
                "section": {"type": "string", "enum": list(SECTIONS)}}),
        _OUTPUT, ("PLANNER",)),
})

for _spec in _REGISTRY.values():
    Draft202012Validator.check_schema(_spec.input_schema())
    Draft202012Validator.check_schema(_spec.output_schema())


def local_tool_definitions(role: str) -> list[dict]:
    if role not in ("PLANNER", "BUYER"):
        raise LocalToolRejected("ROLE_UNSUPPORTED")
    return [spec.response_tool_definition() for spec in _REGISTRY.values() if role in spec.roles]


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
