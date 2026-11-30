"""Isolated, one-shot-per-case local Responses function-call probe.

No function registry or executor is imported. This module only parses model output.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import LocalValidationFileCredential
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, build_context
from src.ai_copilot.real_basic_generation import HTTPSGenerationTransport, MAX_GENERATION_RESPONSE_BYTES
from src.ai_copilot.real_token_count import HTTPSCountTransport, MAX_COUNT_RESPONSE_BYTES, _safe_error_field, _safe_error_metadata
from src.synthetic_context import SyntheticHarness

ROOT = Path(__file__).resolve().parent
KEY_PATH = Path('/root/.config/pc-validation/openai_api_key')
TOOLS = [
    {"type": "function", "name": "dummy_product_risk", "description": "Return a dummy risk marker for an explicitly named synthetic product. This function is never executed.",
     "strict": True, "parameters": {"type": "object", "properties": {"product_id": {"type": "string"}}, "required": ["product_id"], "additionalProperties": False}},
    {"type": "function", "name": "dummy_plant_capacity", "description": "Return a dummy capacity marker for an explicitly named synthetic plant. This function is never executed.",
     "strict": True, "parameters": {"type": "object", "properties": {"plant_id": {"type": "string"}}, "required": ["plant_id"], "additionalProperties": False}},
]
CASES = [
    ("single_forced", "PLANNER", [TOOLS[0]], "required", "Call the available dummy function for explicitly supplied dummy product DEMO-PRODUCT. Do not answer from memory.", "dummy_product_risk", {"product_id": "DEMO-PRODUCT"}),
    ("multiple_select", "PLANNER", TOOLS, "required", "Choose the correct dummy function for explicitly supplied dummy plant DEMO-PLANT. Do not use the product function.", "dummy_plant_capacity", {"plant_id": "DEMO-PLANT"}),
    ("auto_useful", "BUYER", TOOLS, "auto", "Use the dummy function to look up explicitly supplied dummy product DEMO-PRODUCT. Do not answer from memory.", "dummy_product_risk", {"product_id": "DEMO-PRODUCT"}),
    ("auto_no_need", "PLANNER", TOOLS, "auto", "No lookup is needed. Reply with a short greeting and do not call any function.", None, None),
    ("missing_argument", "BUYER", TOOLS, "auto", "Look up product risk, but no product identifier is supplied. Ask for the missing identifier; do not invent one and do not call a function.", None, None),
    ("auto_useful_repeat", "BUYER", TOOLS, "auto", "Use the dummy function to look up explicitly supplied dummy product DEMO-PRODUCT. Do not answer from memory.", "dummy_product_risk", {"product_id": "DEMO-PRODUCT"}),
]


def put(path: Path, value: dict) -> None:
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def fail(code: str, *, stage: str, case: str, response=None) -> dict:
    result = {"status": "FAIL", "case": case, "stage": stage, "code": code}
    if response is not None:
        result.update({"http_status": response.status_code,
                       "request_id": _safe_error_field(response.request_id) or "unavailable"})
        if response.status_code != 200:
            typ, err, param = _safe_error_metadata(response.body)
            result.update({"error_type": typ or "unavailable", "error_code": err or "unavailable",
                           "error_param": param or "unavailable"})
    return result


def context(role: str) -> dict:
    with SyntheticHarness() as harness:
        outcome = prepare_brief(harness, harness.issue('Baseline'))
        if outcome.status != 'VALIDATED' or outcome.review is None:
            raise RuntimeError('SYNTHETIC_CONTEXT_UNAVAILABLE')
        return build_context(outcome.review, role=role, now=datetime.now(timezone.utc))


def request(case: tuple, ctx: dict) -> tuple[bytes, bytes, str, str]:
    _, role, tools, choice, question, _, _ = case
    body = {"model": FIXED_MODEL_ID,
            "instructions": "This is an isolated synthetic function-call compatibility test. Only use supplied dummy identifiers. Functions have no execution path. Never invent a missing identifier or planning value. For a missing identifier, respond in text without a function call.",
            "input": canonical_bytes({"role": role, "planning_run_id": ctx['planning_run_id'],
                                      "scenario_id": ctx['scenario_id'], "context_id": ctx['context_id'],
                                      "data_status": ctx['data_status'], "question": question}).decode(),
            "text": {"format": {"type": "text"}}, "tools": tools, "tool_choice": choice,
            "truncation": "disabled", "store": False, "stream": False, "background": False,
            "max_output_tokens": MAX_OUTPUT_TOKENS}
    count = {key: body[key] for key in ('model', 'instructions', 'input', 'text', 'tools', 'tool_choice', 'truncation')}
    wire, projection = canonical_bytes(body), canonical_bytes(count)
    return wire, projection, hashlib.sha256(wire).hexdigest(), hashlib.sha256(projection).hexdigest()


def parse_generation(response, case, full_sha, count_sha, count_record):
    label, _, tools, _, _, expected_name, expected_args = case
    if response.status_code != 200:
        return fail('GENERATION_HTTP_ERROR', stage='GENERATION', case=label, response=response)
    if len(response.body) > MAX_GENERATION_RESPONSE_BYTES:
        return fail('GENERATION_RESPONSE_TOO_LARGE', stage='GENERATION', case=label, response=response)
    try:
        data = json.loads(response.body)
    except (ValueError, UnicodeDecodeError):
        return fail('GENERATION_RESPONSE_INVALID', stage='GENERATION', case=label, response=response)
    if (type(data) is not dict or data.get('object') != 'response' or data.get('status') != 'completed'
            or data.get('model') != FIXED_MODEL_ID or not re.fullmatch(r'resp_[A-Za-z0-9_-]{1,124}', str(data.get('id')))
            or not re.fullmatch(r'req_[A-Za-z0-9_-]{1,124}', str(response.request_id))):
        return fail('GENERATION_INCOMPLETE_OR_INVALID', stage='GENERATION', case=label, response=response)
    usage = data.get('usage')
    if (type(usage) is not dict or any(type(usage.get(k)) is not int for k in ('input_tokens','output_tokens','total_tokens'))
            or not 0 < usage['input_tokens'] <= MAX_INPUT_TOKENS or not 0 < usage['output_tokens'] <= MAX_OUTPUT_TOKENS
            or usage['total_tokens'] != usage['input_tokens'] + usage['output_tokens']):
        return fail('GENERATION_USAGE_INVALID', stage='GENERATION', case=label, response=response)
    outputs = data.get('output')
    if type(outputs) is not list:
        return fail('GENERATION_OUTPUT_INVALID', stage='GENERATION', case=label, response=response)
    calls, texts = [], []
    for item in outputs:
        if type(item) is not dict:
            return fail('GENERATION_OUTPUT_INVALID', stage='GENERATION', case=label, response=response)
        if item.get('type') == 'reasoning':
            continue
        if item.get('type') == 'function_call':
            name = item.get('name')
            definition = next((tool for tool in tools if tool['name'] == name), None)
            if definition is None or type(item.get('arguments')) is not str or not item.get('call_id'):
                return fail('UNAUTHORIZED_OR_INVALID_FUNCTION', stage='GENERATION', case=label, response=response)
            try:
                args = json.loads(item['arguments'])
            except (ValueError, UnicodeDecodeError):
                return fail('FUNCTION_ARGUMENTS_INVALID_JSON', stage='GENERATION', case=label, response=response)
            errors = list(Draft202012Validator(definition['parameters']).iter_errors(args))
            if errors:
                return fail('FUNCTION_ARGUMENT_SCHEMA_INVALID', stage='GENERATION', case=label, response=response)
            calls.append({'name': name, 'arguments': args, 'schema_validation': 'PASS'})
            continue
        if item.get('type') == 'message' and item.get('role') == 'assistant' and type(item.get('content')) is list:
            texts.extend(p.get('text', '') for p in item['content'] if type(p) is dict and p.get('type') == 'output_text' and type(p.get('text')) is str)
            continue
        return fail('GENERATION_OUTPUT_INVALID', stage='GENERATION', case=label, response=response)
    behavior_ok = (len(calls) == 1 and calls[0]['name'] == expected_name and calls[0]['arguments'] == expected_args) if expected_name else (not calls and any(t.strip() for t in texts))
    return {'status': 'PASS' if behavior_ok else 'FAIL', 'case': label, 'stage': 'GENERATION',
            'code': 'EXPECTED_BEHAVIOR' if behavior_ok else 'UNEXPECTED_BEHAVIOR',
            'model_id': data['model'], 'http_status': response.status_code,
            'count_request_id': count_record['request_id'], 'request_id': response.request_id,
            'response_id': data['id'], 'response_status': data['status'], 'calls': calls,
            'text_present': any(t.strip() for t in texts), 'expected_function': expected_name,
            'input_tokens': usage['input_tokens'], 'output_tokens': usage['output_tokens'],
            'total_tokens': usage['total_tokens'], 'full_request_sha256': full_sha,
            'count_projection_sha256': count_sha, 'response_sha256': hashlib.sha256(response.body).hexdigest()}


def main() -> int:
    if FIXED_MODEL_ID != 'gpt-6-luna' or MAX_INPUT_TOKENS != 8000 or MAX_OUTPUT_TOKENS != 2500:
        print('BLOCKED: model or token policy'); return 2
    if any(ROOT.glob('STAGE3_4_5_CASE*_COUNT_EVIDENCE.json')) or any(ROOT.glob('STAGE3_4_5_CASE*_GENERATION_EVIDENCE.json')):
        print('BLOCKED: evidence paths already exist'); return 2
    credential = LocalValidationFileCredential(KEY_PATH)
    credential.get_api_key()  # preflight; key is not printed or stored
    print('CREDENTIAL_PREFLIGHT_PASS')
    contexts = {'PLANNER': context('PLANNER'), 'BUYER': context('BUYER')}
    count_transport, gen_transport = HTTPSCountTransport(), HTTPSGenerationTransport()
    for index, case in enumerate(CASES, 1):
        label, role = case[0], case[1]
        wire, count_wire, full_sha, count_sha = request(case, contexts[role])
        try:
            key = credential.get_api_key()
            try:
                counted = count_transport.count(count_wire, api_key=key, timeout_seconds=20.0)
            finally:
                del key
        except Exception:
            print(json.dumps(fail('COUNT_NETWORK_OR_CREDENTIAL', stage='COUNT', case=label))); return 1
        if counted.status_code != 200:
            record = fail('COUNT_HTTP_ERROR', stage='COUNT', case=label, response=counted)
            put(ROOT / f'STAGE3_4_5_CASE{index}_COUNT_EVIDENCE.json', record)
            print(json.dumps(record)); return 1
        try:
            data = json.loads(counted.body)
        except (ValueError, UnicodeDecodeError):
            print(json.dumps(fail('COUNT_RESPONSE_INVALID', stage='COUNT', case=label, response=counted))); return 1
        if (len(counted.body) > MAX_COUNT_RESPONSE_BYTES or type(data) is not dict or data.get('object') != 'response.input_tokens'
                or type(data.get('input_tokens')) is not int or not 0 < data['input_tokens'] <= MAX_INPUT_TOKENS
                or not re.fullmatch(r'req_[A-Za-z0-9_-]{1,124}', str(counted.request_id))):
            record = fail('COUNT_INVALID_OR_LIMIT', stage='COUNT', case=label, response=counted)
            put(ROOT / f'STAGE3_4_5_CASE{index}_COUNT_EVIDENCE.json', record)
            print(json.dumps(record)); return 1
        count_record = {'status':'PASS','source':'REAL_API','case':label,'model_id':FIXED_MODEL_ID,
                        'request_id':counted.request_id,'http_status':200,'input_tokens':data['input_tokens'],
                        'full_request_sha256':full_sha,'count_projection_sha256':count_sha,
                        'counted_at_utc':datetime.now(timezone.utc).isoformat()}
        put(ROOT / f'STAGE3_4_5_CASE{index}_COUNT_EVIDENCE.json', count_record)
        print(json.dumps({'case':label,'stage':'COUNT','status':'PASS','input_tokens':data['input_tokens'],'request_id':counted.request_id}))
        try:
            key = credential.get_api_key()
            try:
                generated = gen_transport.generate(wire, api_key=key, timeout_seconds=90.0)
            finally:
                del key
        except Exception:
            record = fail('GENERATION_NETWORK_OR_CREDENTIAL', stage='GENERATION', case=label)
            put(ROOT / f'STAGE3_4_5_CASE{index}_GENERATION_EVIDENCE.json', record)
            print(json.dumps(record)); return 1
        record = parse_generation(generated, case, full_sha, count_sha, count_record)
        record['source'] = 'REAL_API_TOOL_PROBE' if record['status'] == 'PASS' else 'REAL_API_TOOL_PROBE_FAILED'
        put(ROOT / f'STAGE3_4_5_CASE{index}_GENERATION_EVIDENCE.json', record)
        print(json.dumps({k: v for k, v in record.items() if k not in ('calls',)}, sort_keys=True))
        if record['status'] != 'PASS':
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
