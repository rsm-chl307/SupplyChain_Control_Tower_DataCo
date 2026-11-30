"""Offline checks for the isolated Dummy Function response parser."""
import json
import unittest

from src.ai_copilot.real_basic_generation import GenerationHTTPResponse
from tmp.run_stage3_4_5_tool_probe import CASES, parse_generation, request


class ToolProbeTests(unittest.TestCase):
    def response(self, output):
        body = {"object": "response", "status": "completed", "model": "gpt-6-luna",
                "id": "resp_test123", "output": output,
                "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}}
        return GenerationHTTPResponse(200, json.dumps(body).encode(), "req_test123")

    def parse(self, case, output):
        return parse_generation(self.response(output), case, "a" * 64, "b" * 64,
                                {"request_id": "req_count123"})

    def test_valid_function_call(self):
        output = [{"type": "function_call", "name": "dummy_product_risk",
                   "call_id": "call_test", "arguments": '{"product_id":"DEMO-PRODUCT"}'}]
        record = self.parse(CASES[0], output)
        self.assertEqual(record["status"], "PASS")
        self.assertEqual(record["calls"][0]["schema_validation"], "PASS")

    def test_invalid_tool_arguments_rejected(self):
        output = [{"type": "function_call", "name": "dummy_product_risk",
                   "call_id": "call_test", "arguments": '{"plant_id":"DEMO-PLANT"}'}]
        self.assertEqual(self.parse(CASES[0], output)["code"], "FUNCTION_ARGUMENT_SCHEMA_INVALID")

    def test_unknown_function_rejected(self):
        output = [{"type": "function_call", "name": "unknown",
                   "call_id": "call_test", "arguments": '{}'}]
        self.assertEqual(self.parse(CASES[0], output)["code"], "UNAUTHORIZED_OR_INVALID_FUNCTION")

    def test_no_call_when_not_needed(self):
        output = [{"type": "message", "role": "assistant",
                   "content": [{"type": "output_text", "text": "Hello."}]}]
        self.assertEqual(self.parse(CASES[3], output)["status"], "PASS")

    def test_request_includes_tool_schemas_in_count_projection(self):
        ctx = {"planning_run_id": "R-1", "scenario_id": "Baseline",
               "context_id": "ctx-test", "data_status": "SYNTHETIC"}
        wire, count_wire, _, _ = request(CASES[1], ctx)
        full, counted = json.loads(wire), json.loads(count_wire)
        self.assertEqual(full["tools"], counted["tools"])
        self.assertEqual(full["tool_choice"], counted["tool_choice"])
        self.assertEqual(full["max_output_tokens"], 2500)


if __name__ == "__main__":
    unittest.main()
