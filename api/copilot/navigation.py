"""The page of the web app that belongs to a checked Copilot answer (docs/web_app/COPILOT_NAVIGATION_PLAN.md).

Code decides, never the model: the target uses only pages in ``PAGES`` and identifiers that exist in the plan. The
answer itself is not changed. ``cited`` holds one entry per checked number: scenario, product, plant, week and
field, where an unknown part is None.
"""
from __future__ import annotations

import re
from typing import Any

PAGES = ('overview', 'risks', 'investigation', 'capacity', 'scenarios', 'materials')
MAX_OTHERS = 4  # with the first one: the five of a "top five"

SCENARIO_NAMES = {
    'Baseline': r'\bbaseline\b|基準|基准',
    'Demand_Surge': r'\bdemand[ _]surge\b|需求暴增|需求激增|需求變動(?!及)|需求变动',
    'Capacity_Disruption': r'\bcapacity[ _]disruption\b|產能中斷|产能中断',
    'Combined_Stress': r'\bcombined([ _]stress)?\b|複合壓力|复合压力|需求及產能變動',
}
# Questions about a word or a rule: the page stays as it is.
DEFINITION = re.compile(
    r"\bwhat (does|do|counts|is meant|is an?|is the meaning)\b.*\b(count|mean|definition|as)\b|\bhere,|\bcan it go\b"
    r"|\bhow (is|are) .*(calculated|defined|decided|set)\b|\b(diff|difference) between\b"
    r"|怎麼(算|定|計算|決定)|如何(算|定|計算|決定)|什麼意思|意思是|定義|規則|可以同時|會被取消|單位是什麼|有考慮",
    re.IGNORECASE)
# The plan holds no such data for the Copilot, or the period lies outside the plan.
OUTSIDE = re.compile(
    r"\bcosts?\b|\bprices?\b|\bmargin|\bprofit|\brevenue|\bcustomers?\b|\boperators?\b|\bstaff|\bnext (month|quarter|year)\b"
    r"|\b(may|june|july)\b|成本|價格|毛利|利潤|營收|客戶|人力|下個月|下一季|明年", re.IGNORECASE)
MATERIALS = re.compile(r"\bsuppliers?\b|\blead[- ]?times?\b|\b(raw )?materials?\b|\bpurchase orders?\b"
                       r"|供應商|交期|前置時間|物料|原料|布料|採購單|跟哪家買", re.IGNORECASE)
# Of these, the questions answered by the second tab of the page (suppliers and orders).
SUPPLY = re.compile(r"\bsuppliers?\b|\blead[- ]?times?\b|\bpurchase orders?\b|供應商|交期|前置時間|採購單|跟哪家買", re.IGNORECASE)
CAUSE = re.compile(r"\bwhy\b|\bcauses?\b|\bdriving\b|\breasons?\b|為什麼|為何|原因|造成", re.IGNORECASE)
COMPARE = re.compile(r"\bvs\.?\b|\bversus\b|\bcompared?\b|\bfrom\b.+\bto\b|比(基準|較)|跟.+比|各情境|個情境", re.IGNORECASE)
# The question asks for a new subject, so the subject of the previous answer is not kept.
CHOICE = re.compile(r"\bwhich\b|\b(most|top|worst|best|first|highest|lowest|biggest)\b|#1|哪|最|第[一二三]|前[三五十\d]",
                    re.IGNORECASE)
PRODUCT_WORDS = re.compile(r"\b(products?|items?|skus?)\b|產品|品項|哪幾個料", re.IGNORECASE)
CAPACITY_FIELDS = re.compile(r'Utilization|Workload|Capacity|Bottleneck')
RISK_FIELDS = re.compile(r'Risk|Product_Count|Products')


def _named(patterns: dict[str, str], text: str) -> list[str]:
    """Keys whose pattern occurs in the text, in the order of the text."""
    found = []
    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            found.append((match.start(), key))
    return [key for _, key in sorted(found)]


def _unique(values) -> list:
    return [value for value in dict.fromkeys(values) if value]


def cited_rows(tool_answer, labels: dict[str, str]) -> list[dict[str, Any]]:
    """The checked numbers of an answer with the scenario, product, plant and week they belong to."""
    records = {}
    for execution in tool_answer.executions:
        for record in execution.result.get('records', ()):
            records[(execution.tool_name, record['source_ref'])] = (record['values'], execution.result['scenario_id'])
    rows = []
    for fact in tool_answer.facts:
        values, scenario = records.get((fact.get('tool_name'), fact.get('source_ref')), ({}, None))
        product = values.get('Product Card Id')
        plant = values.get('Plant_ID')
        if product is not None:  # A label reads "Performance T-Shirt (1006)".
            product = labels.get(str(product), str(product)).rsplit('(', 1)[-1].rstrip(')')
        if plant is not None:
            plant = labels.get(str(plant), str(plant))
        rows.append({'scenario': values.get('Scenario') or scenario, 'product': product, 'plant': plant,
                     'week': values.get('Order_Date'), 'field': fact.get('field')})
    return rows


def plan_catalog(plan) -> dict[str, Any]:
    """The identifiers a target may use, read from the published plan."""
    allocation = plan.outputs['allocation']
    names = allocation[['Product Card Id', 'Product Name']].astype(str).drop_duplicates('Product Card Id')
    return {
        'scenarios': list(plan.outputs['performance']['Scenario'].astype(str).unique()),
        'products': dict(zip(names['Product Card Id'], names['Product Name'])),
        'plants': sorted(allocation['Plant_ID'].astype(str).unique()),
        'has_materials': bool(plan.extra and 'material_results' in plan.extra),
    }


def view_target(question: str, answer_text: str, cited: list[dict[str, Any]], *, whatif: bool, active: str,
                scenarios: list[str], products: dict[str, str], plants: list[str],
                has_materials: bool, previous: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """``{'open': bool, 'page', 'params', 'name', 'others'}`` or None when the page stays.

    ``open`` is False for a target that is only offered as a button. ``products`` maps the ID to its name.
    ``previous`` is the last target of the same conversation.
    """
    if whatif:  # No page shows a simulation that was not saved.
        return None
    if MATERIALS.search(question) and has_materials:
        params = {'scenario': active}
        if SUPPLY.search(question):
            params['tab'] = 'supply'
        return {'open': False, 'page': 'materials', 'params': params, 'name': None, 'others': []}
    if not cited or DEFINITION.search(question) or OUTSIDE.search(question):
        return None

    # 1. What the question names. Names are searched before IDs, so that "Headlamp" and "1015" both work.
    product_patterns = {key: rf"{re.escape(name)}s?(?!\w)|(?<!\w){re.escape(key)}(?!\w)" for key, name in products.items()}
    plant_patterns = {key: rf"(?<![\w-]){re.escape(key)}(?![\w-])" for key in plants}
    scenario_patterns = {key: SCENARIO_NAMES.get(key, re.escape(key).replace('_', '[ _]')) for key in scenarios}
    asked_products = _named(product_patterns, question)
    asked_plants = _named(plant_patterns, question)
    asked_scenarios = _named(scenario_patterns, question)

    # 2. What the answer used, in the order of its text; for a ranking the first is the top of the list.
    cited_products = _unique(row['product'] for row in cited if row['product'] in products)
    cited_plants = _unique(row['plant'] for row in cited if row['plant'] in plants)
    text_products = [key for key in _named(product_patterns, answer_text) if key in cited_products]
    text_plants = [key for key in _named(plant_patterns, answer_text) if key in cited_plants]
    cited_products = _unique(text_products + cited_products)
    cited_plants = _unique(text_plants + cited_plants)

    # 3. The scenario: named in the question, else the changed scenario that was read, else the active one.
    cited_changed = _unique(row['scenario'] for row in cited if row['scenario'] in scenarios and row['scenario'] != 'Baseline')
    asked_changed = [key for key in asked_scenarios if key != 'Baseline']
    cited_scenarios = _unique(row['scenario'] for row in cited)
    compares = (len(asked_scenarios) > 1 or len(cited_changed) > 1
                or bool(COMPARE.search(question) and len(cited_scenarios) > 1))
    if asked_changed:
        scenario = asked_changed[0]
    elif asked_scenarios and not compares:
        scenario = asked_scenarios[0]
    elif cited_changed and active not in cited_changed:
        scenario = cited_changed[0]
    else:
        scenario = active

    # 4. The page. A named product or plant decides first; then the kind of question; then the subject of the previous
    #    answer, when the question goes on with it ("what should I do about them?"); then the cited numbers.
    kept = (previous or {}).get('params', {})
    kept_product = kept.get('product') if kept.get('product') in cited_products else None
    kept_plant = kept.get('plant') if kept.get('plant') in cited_plants else None
    # The numbers of the leading product, of plants and of the whole plan: the largest group is the subject.
    fields = ' '.join(str(row['field']) for row in cited)
    product_rows = sum(row['product'] in cited_products[:1] for row in cited)
    plant_rows = sum(row['product'] is None and row['plant'] is not None for row in cited)
    total_rows = sum(row['product'] is None and row['plant'] is None for row in cited)
    if asked_products:
        page, entities = 'product', asked_products
    elif asked_plants:
        page, entities = 'capacity', asked_plants
    elif compares:
        page, entities = 'scenarios', []
    elif PRODUCT_WORDS.search(question) and cited_products:
        page, entities = 'product', cited_products
    elif kept_product and not CHOICE.search(question):
        page, entities = 'product', _unique([kept_product] + cited_products)
    elif kept_plant and not CHOICE.search(question):
        page, entities = 'capacity', _unique([kept_plant] + cited_plants)
    elif total_rows and total_rows >= max(product_rows, plant_rows):
        page, entities = 'overview', []
        if RISK_FIELDS.search(fields):
            page = 'product'
        elif all(CAPACITY_FIELDS.search(str(row['field'])) for row in cited):
            page = 'capacity'
    elif cited_products and product_rows > plant_rows:
        page, entities = 'product', cited_products
    elif cited_plants:
        page, entities = 'capacity', cited_plants
    else:
        page, entities = 'overview', []

    # 5. The address, with the next entities of the answer as further buttons.
    key = 'plant' if page == 'capacity' else 'product'
    page = {'product': 'risks'}.get(page, page)
    weeks = _unique(row['week'] for row in cited if entities and row[key] == entities[0])
    cause = page == 'risks' and entities and CAUSE.search(question)
    targets = []
    for entity in entities[:MAX_OTHERS + 1] or [None]:
        params = {'scenario': scenario}
        if entity:
            params[key] = entity
        targets.append({'page': 'investigation' if cause else page, 'params': params,
                        'name': products.get(entity, entity)})
    if len(weeks) == 1 and targets[0]['page'] in ('capacity', 'investigation'):
        targets[0]['params']['week'] = weeks[0]
    # The part of the page that shows the asked numbers.
    if page == 'overview' and sum(row['week'] is not None for row in cited) > len(cited) / 2:
        targets[0]['params']['show'] = 'weekly'
    if page == 'scenarios' and sum('Backlog' in str(row['field']) for row in cited) > len(cited) / 2:
        targets[0]['params']['metric'] = 'backlog'
    return {'open': True, **targets[0], 'others': targets[1:]}
