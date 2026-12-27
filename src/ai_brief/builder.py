"""Projection/provenance only. No Planning execution or new KPI formulas."""
from dataclasses import dataclass,field
import hashlib,json,math
import pandas as pd

from src.ai_brief.adapter import SourceBundle, SourceBlocked
from src.ai_brief.contract import (KINDS, PROFILE_DATA_MODES, RUN_FIELDS,SCOPE_FIELDS,SECTIONS,VERSION,DEFINITIONS,PRIVACY,
                                   BriefRejected,canonical_bytes)
from src.planning_inputs import resolve_shortage_policy
from src.planning_risk import plant_bottleneck_summary,plant_week_extremes,plant_capacity_change,backlog_peak,risk_overview,plant_week_utilization, product_week_detail, service_fill_detail, in_week_fill_rate,product_plant_map,product_risk_ranking,product_stock_timeline,TIMELINE_DATE_FIELDS,risk_driver_details,investigation_views

LIMITATIONS=(
 'Demand basis is declared by the source configuration; no forecast model is generated.',
 'Synthetic workload standards and capacity recipes must be labeled in input assumptions.',
 'Cross-product ranking retains product priority; backlog is served first within each product.',
 'Receipt Order_Date is explicitly the week supply is usable.',
 'No production lead-time configuration or procurement optimization.',
 # Owner decision 2026-12-14 (Copilot brief fix): the two limitations a line/material run publishes.
 'Weekly time buckets: changeover is charged per product change on a line, not sequenced within the week.',
 'Planned purchase orders are assumed to arrive on time; needs inside the supplier lead time are reported as past-due releases.')

@dataclass(frozen=True,slots=True)
class DraftBrief:
    _json: bytes=field(repr=False)
    _bundle: SourceBundle=field(repr=False)
    max_records: int=2
    profile: str='compact'
    def as_dict(self):return json.loads(self._json)


def scalar(value):
    """Serialization only; does not replace missing source values with zero."""
    if value is None or value is pd.NA or pd.isna(value):return None
    if isinstance(value,pd.Timestamp):return value.date().isoformat()
    if hasattr(value,'item'):value=value.item()
    if isinstance(value,float) and not math.isfinite(value):raise BriefRejected('Non-finite source value')
    if type(value) not in (str,int,float,bool):raise BriefRejected('Unsupported source scalar')
    return value


# C1 (Owner decision 2026-12-10): the Copilot Brief keeps every row; these numbers are now the rows one unfiltered
# read returns (local_tool_gateway), in the Brief's problem-first order.
# Owner decision 2026-12-05 (Copilot items 9a/10): records per section for the Copilot profile. The compact
# profile (default) keeps max_records (1..4) for every section, so offline evaluation cases are unchanged.
# risk_analysis lists every product's risk row before driver rows. capacity_analysis (2026-12-06, item F): the
# scenario total, one summary per plant, then plant-week pools (64 = 1 + 15 plants + 48 pools).
COPILOT_SECTION_RECORDS={'data_quality':8,'planning_summary':40,'capacity_analysis':64,'service_analysis':32,
                         'inventory_analysis':24,'risk_analysis':49,'root_cause_evidence':8,'scenario_comparison':12,
                         'system_limitations':7}


def _number(row,key):
    """A finite float from a record row, or 0.0 when missing."""
    try:
        x=float(row.get(key))
    except (TypeError,ValueError):
        return 0.0
    return x if x==x and x not in (float('inf'),float('-inf')) else 0.0


def _problem_rows_first(section,candidates):
    """Copilot profile only (Owner decision 2026-12-10, truncation option B).

    Before the per-section row limit applies, the detail rows a planner or buyer is most likely to ask about
    come first: inventory rows by ending backlog (largest first), capacity pools with a workload shortage by
    unmet workload (largest first), and failed data checks. risk_analysis already follows the engine's risk order. Summary rows keep their leading position; ties keep the source order, so
    the selection stays deterministic. Values and source_ref indexes are unchanged.
    """
    keys={'inventory_analysis':('product_week',lambda r:(-_number(r,'Ending_Backlog'),-_number(r,'Ending_Horizon_Backlog'))),
          'capacity_analysis':('plant_week',lambda r:(not bool(r.get('Workload_Shortage')),-_number(r,'Unmet_Workload'),
                                                _number(r,'Remaining_Workload_Capacity'))),
          'data_quality':('check',lambda r:(r.get('Passed') is not False,))}
    if section not in keys:
        return candidates
    kind,key=keys[section]
    # Detail rows are sorted in place of the first one, so rows before and after them keep their position.
    first=next((i for i,c in enumerate(candidates) if c[0]==kind),None)
    if first is None:
        return candidates
    detail=sorted((c for c in candidates if c[0]==kind),key=lambda c:key(c[1]))  # sorted() is stable.
    rest=[c for c in candidates if c[0]!=kind]
    return rest[:first]+detail+rest[first:]


def identifier_aliases(initial_state: pd.DataFrame, profile: str='compact') -> dict[str,str]:
    """Private aliases for raw plant and product identifiers.

    compact: one shared sequence (P-1, P-2, ...) over plants and products, as approved for the offline stages.
    copilot (Owner decision 2026-12-05, item B): separate sequences, products PRD-n and plants PLT-n, so an
    answer cannot present a product as a plant.
    """
    plants=sorted({str(v) for v in initial_state.Plant_ID})
    products=sorted({str(v) for v in initial_state['Product Card Id']})
    if profile=='copilot':
        if set(plants)&set(products):raise BriefRejected('Plant and product identifiers overlap')
        return {**{v:f'PLT-{i}' for i,v in enumerate(plants,1)},**{v:f'PRD-{i}' for i,v in enumerate(products,1)}}
    return {v:f'P-{i}' for i,v in enumerate(sorted(set(plants)|set(products)),1)}


def whatif_plants(bundle: SourceBundle, profile: str) -> tuple[tuple[str,str],...] | None:
    """(PLT-n alias, raw plant ID) pairs for the Copilot what-if; None keeps the Stage 6 P1 definition."""
    if profile!='copilot':return None
    aliases=identifier_aliases(bundle.tables()['initial_state'],profile)
    return tuple(sorted(((a,r) for r,a in aliases.items() if a.startswith('PLT-')),key=lambda p:int(p[0][4:])))


def alias_display_labels(bundle: SourceBundle, profile: str) -> dict[str,str]:
    """Copilot profile only: alias -> label for showing answers to the user (never sent to the AI).

    Products read "Name (ID)" and plants their own ID, so PRD-6 is shown as "Performance T-Shirt (1006)".
    """
    if profile!='copilot':return {}
    t=bundle.tables()
    names=(t['allocation'][['Product Card Id','Product Name']].astype(str).drop_duplicates('Product Card Id')
           .set_index('Product Card Id')['Product Name'].to_dict())
    labels={}
    for raw,alias in identifier_aliases(t['initial_state'],profile).items():
        labels[alias]=f'{names[raw]} ({raw})' if alias.startswith('PRD-') and raw in names else raw
    return labels


def build_draft(bundle: SourceBundle, *, max_records: int=2, profile: str='compact') -> DraftBrief:
    if type(bundle) is not SourceBundle or type(max_records) is not int or not 1<=max_records<=4:
        raise BriefRejected('Verified source bundle and row bound 1..4 required')
    if profile not in ('compact','copilot'):
        raise BriefRejected('Unknown brief record profile')
    bundle.revalidate()
    m,t=bundle.manifest(),bundle.tables();scenario=bundle.scenario
    if (m.get('Data_Mode') not in PROFILE_DATA_MODES[profile] or
        not t['demand_coverage'].Coverage_Status.isin(['OBSERVED_ZERO','OBSERVED_DEMAND']).all()):
        raise BriefRejected('Only approved fully covered synthetic planning results are supported')
    report=m['Input_Validation']
    approved_assumption={'Name':'complete_order_extract','Value':True,
      'Reason':'No-order internal-lifespan weeks treated as covered zero; edge/outside-lifespan weeks remain UNKNOWN',
      'Classification':'SYNTHETIC_ASSUMPTION'}
    if report.get('Errors') or any(a!=approved_assumption for a in report.get('Assumptions',[])):
        raise BriefRejected('Unreviewed input errors/assumptions; only the pinned complete fixture is supported')
    allowed_warning='USER_PROVIDED means supplied by the user, not independently verified historical fact.'
    if any(w!=allowed_warning for w in report.get('Warnings',[])):
        raise BriefRejected('Unreviewed source warning text')
    quantity=m['Scope']['Quantity_Unit'];workloads=set(t['workload_factors'].Workload_Unit)
    if len(workloads)!=1 or set(t['pools'].Workload_Unit)!=workloads:
        raise BriefRejected('Inconsistent workload units')
    aliases={('P',raw):alias for raw,alias in identifier_aliases(t['initial_state'],profile).items()}
    aliases[('R',str(m['Run_ID']))]='R-1'
    comparison=json.loads(bundle.comparison_json) if bundle.comparison_json else None
    if comparison:aliases[('C',comparison['context']['Comparison_ID'])]='C-1'
    def value(field,v):
        if field=='Scope':
            # Exact existing comparison scope with consistent private aliases.
            v=json.loads(json.dumps(v))
            v['product_ids']=[aliases[('P',str(x))] for x in v['product_ids']]
            v['plant_ids']=[aliases[('P',str(x))] for x in v['plant_ids']]
            return v
        v=scalar(v)
        if field=='Order_Date' and isinstance(v,str):v=pd.Timestamp(v).date().isoformat()
        if v is not None and field in ['Run_ID','Reference_Run_ID','Candidate_Run_ID']:return aliases[('R',v)]
        if v is not None and field in ['Plant_ID','Product Card Id']:return aliases[('P',v)]
        if v is not None and field=='Comparison_ID':return aliases[('C',v)]
        return v
    # Private resolver is reconstructible from immutable bundle; no raw aliases in public JSON.
    sources=[]
    source_rows={k:v['Rows'] for k,v in m['Artifacts'].items()}
    source_rows['run_manifest']=1
    hashes={k:v['SHA256'] for k,v in m['Artifacts'].items()};hashes['run_manifest']=hashlib.sha256(dict(bundle._snapshot)['run_manifest']).hexdigest()
    def provenance(artifact,fields,grain,index=None,pointer=None,definition='published',upstreams=()):
        source='s'+str(len(sources)+1)
        h=hashes[artifact] if artifact in hashes else hashlib.sha256(canonical_bytes([hashes[u] for u in upstreams])).hexdigest()
        sources.append({'source_ref_id':source,'artifact_name':artifact,'artifact_sha256':h,
         'rows':source_rows.get(artifact,1),
         'field_names':list(fields),'native_grain':grain,'Run_ID':'R-1',
         'record_locator':{'kind':'HASH_BOUND_ROW' if index is not None and definition=='published' else 'VIEW_ROW' if definition!='published' else 'MANIFEST_POINTER',
                           'index':index,'pointer':pointer},'definition_ref':definition,'upstream_hashes':[hashes[u] for u in upstreams]})
        return source
    run={k:m.get(k) for k in RUN_FIELDS}
    run.update(Run_ID='R-1',Scenario=scenario,Comparison_ID='C-1' if comparison else None)
    run['source_ref']=provenance('run_manifest',RUN_FIELDS,'Run',pointer='Run+authorized-selection')
    scope={k:m['Scope'].get(k) for k in SCOPE_FIELDS}
    scope.update(Product_IDs=[aliases[('P',str(v))] for v in m['Scope']['Product_IDs']],
                 Plant_IDs=[aliases[('P',str(v))] for v in sorted(t['initial_state'].Plant_ID.unique())],Data_Mode=m['Data_Mode'])
    scope['source_ref']=provenance('run_manifest',SCOPE_FIELDS,'Run',pointer='Scope+initial_state.Plant_ID.unique',upstreams=('initial_state',))
    brief={'brief_version':VERSION,'brief_status':'DRAFT','schema_version':'ai_brief_1.0',
           'definition_version':DEFINITIONS,'privacy_policy_version':PRIVACY,'run_context':run,'data_scope':scope,'source_manifest':sources}
    rows={s:[] for s in SECTIONS}
    def add(section,kind,row,artifact,grain,index=None,pointer=None,definition='published',upstreams=()):
        rows[section].append((kind,row,artifact,grain,index,pointer,definition,upstreams))
    def frame(section,kind,f,artifact,grain,definition='published',upstreams=()):
        if definition!='published':source_rows[artifact]=len(f)
        for idx,row in f.iterrows():add(section,kind,row,artifact,grain,int(idx),None,definition,upstreams)
    selected=t['allocation'].loc[t['allocation'].Scenario.eq(scenario)]
    pools=t['pools'].loc[t['pools'].Scenario.eq(scenario)]
    perf=t['performance'].loc[t['performance'].Scenario.eq(scenario)]
    summary=perf.loc[perf.Aggregation_Level.eq('Scenario')]
    if len(summary)!=1:raise BriefRejected('Scenario summary missing or ambiguous')
    add('data_quality','quality',m['Input_Validation'],'run_manifest','Run',pointer='Input_Validation')
    for idx,row in enumerate(report.get('Assumptions',[])):
        add('data_quality','assumption',row,'run_manifest','Run',pointer=f'Input_Validation.Assumptions.{idx}')
    frame('data_quality','check',t['validation_result'],'validation_result','Check occurrence')
    for idx,row in enumerate(m['Input_Validation']['Sources']):add('data_quality','source',row,'run_manifest','Source',pointer=f'Input_Validation.Sources.{idx}')
    for idx,row in enumerate(m['Configuration']['scenarios']):
        if row['Scenario']==scenario:
            # Projection only: the engine's own rule gives the policy label and share for either input form.
            policy,lost_pct=resolve_shortage_policy(row)
            row={**row,'Backlog_Policy':policy,'Lost_Sales_Pct':lost_pct}
            add('planning_summary','scenario_config',row,'run_manifest','Scenario',pointer=f'Configuration.scenarios.{idx}')
    frame('planning_summary','summary',summary,'performance_result','Scenario')
    add('planning_summary','config',m['Configuration'],'run_manifest','Run',pointer='Configuration')
    if profile=='copilot':
        # Owner decision 2026-12-10: which plant makes each product, and its priority.
        mapping=product_plant_map(selected).reset_index(drop=True)
        source_rows['product_plant']=len(mapping)
        for idx in range(len(mapping)):
            add('planning_summary','product_plant',mapping.iloc[idx],'product_plant','Scenario × Product',idx,None,'planning_risk',('allocation_result',))
    frame('capacity_analysis','capacity',summary,'performance_result','Scenario')
    if profile=='copilot':
        plants=plant_bottleneck_summary(pools).merge(plant_week_extremes(pools),on=['Scenario','Plant_ID'],how='left',
                                                     validate='one_to_one')
        capacity_change=plant_capacity_change(pools)
        plants=plants.merge(capacity_change,on=['Scenario','Plant_ID'],how='left',validate='one_to_one').reset_index(drop=True)
        source_rows['plant_summary']=len(plants)
        for idx in range(len(plants)):
            add('capacity_analysis','plant_summary',plants.iloc[idx],'plant_summary','Scenario × Plant',idx,None,'planning_risk',('capacity_pools',))
    if profile=='copilot':
        # Owner decision 2026-12-10: plant-week pools carry their utilization (same pools, same order).
        weeks=plant_week_utilization(pools).reset_index(drop=True)
        source_rows['plant_week']=len(weeks)
        for idx in range(len(weeks)):
            add('capacity_analysis','plant_week',weeks.iloc[idx],'plant_week','Scenario × Plant × Week',idx,None,'planning_risk',('capacity_pools',))
    else:
        frame('capacity_analysis','pool',pools,'capacity_pools','Scenario × Plant × Week')
    weekly=perf.loc[perf.Aggregation_Level.eq('Scenario × Week')]
    if profile=='copilot':
        # Fill rate option C (Owner decision 2026-12-11): the scenario and weekly rows carry In_Week_Fill_Rate.
        by_plant=perf.loc[perf.Aggregation_Level.eq('Scenario × Plant')].sort_values('Plant_ID',kind='mergesort')
        service_rows=service_fill_detail(pd.concat([summary,by_plant,weekly])).reset_index(drop=True)
        source_rows['service_fill']=len(service_rows)
        for idx in range(len(service_rows)):
            level=service_rows.iloc[idx]['Aggregation_Level']
            kind={'Scenario':'service_total','Scenario × Plant':'service_plant'}.get(level,'service_week')
            row=service_rows.iloc[idx]
            if kind=='service_total':row=pd.concat([row,pd.Series(backlog_peak(weekly))])
            add('service_analysis',kind,row,'service_fill',level,idx,None,'planning_risk',('performance_result',))
    else:
        frame('service_analysis','service',summary,'performance_result','Scenario')
    # Copilot (2026-12-10 re-run follow-up): weekly rows also carry the week's ending inventory and backlog, and
    # product-week rows carry demand, delivered and short quantities and the allocation order.
        frame('service_analysis','service',weekly,'performance_result','Scenario × Week')
    frame('inventory_analysis','terminal',summary,'performance_result','Scenario')
    if profile=='copilot':
        detail=product_week_detail(selected).reset_index(drop=True)
        source_rows['product_week']=len(detail)
        for idx in range(len(detail)):
            add('inventory_analysis','product_week',detail.iloc[idx],'product_week','Scenario × Plant × Product × Week',idx,None,'planning_risk',('allocation_result',))
    else:
        frame('inventory_analysis','inventory',selected,'allocation_result','Scenario × Plant × Product × Week')
    product=product_risk_ranking(selected).reset_index(drop=True)
    if profile=='copilot' and len(product):
        # Item C (Owner decision 2026-12-12): first shortfall / zero-stock week and recovery, per product.
        product=product.merge(product_stock_timeline(selected),on=['Scenario','Product Card Id'],how='left',
                              validate='one_to_one').reset_index(drop=True)
        product['Plant_ID']=product['Product Card Id'].map(mapping.set_index('Product Card Id').Plant_ID)
        product['Plant_Capacity_Change_Rate']=product.Plant_ID.map(capacity_change.set_index('Plant_ID').Plant_Capacity_Change_Rate)
        base=product_risk_ranking(t['allocation'].loc[t['allocation'].Scenario.eq('Baseline')])
        if len(base):
            base=base.set_index('Product Card Id')
            product['Baseline_Risk_Category']=product['Product Card Id'].map(base.Risk_Category)
            product['Baseline_Current_Demand_Unfulfilled_Qty']=product['Product Card Id'].map(base.Current_Demand_Unfulfilled_Qty)
            product['Unfulfilled_Change_From_Baseline']=product.Current_Demand_Unfulfilled_Qty-product.Baseline_Current_Demand_Unfulfilled_Qty
        source_rows['product_overview']=1
        add('risk_analysis','risk_overview',{'Scenario':scenario,**risk_overview(product)},'product_overview','Scenario',0,None,'planning_risk',('allocation_result',))
    drivers=risk_driver_details(selected,pools).reset_index(drop=True)
    source_rows.update(product_risk=len(product),risk_driver=len(drivers))
    # Interleave a summary and a detailed driver so default preview represents both.
    for idx in range(max(len(product),len(drivers))):
        if idx<len(product):
            row=product.iloc[idx]
            if profile=='copilot':
                row=row.copy();row['Risk_Rank']=idx+1  # Engine risk order (item G).
                # Fill rate option C (2026-12-11): the product's demand, in-week deliveries and in-week fill rate.
                row['Scenario_Qualified_Demand']=row['Qualified_Demand']
                row['In_Week_Fill_Rate']=in_week_fill_rate(pd.Series([row['Fulfilled_Current_Qty']]),pd.Series([row['Qualified_Demand']])).iloc[0]
            add('risk_analysis','risk_detail' if profile=='copilot' else 'risk',row,'product_risk','Scenario × Product',idx,None,'planning_risk',('allocation_result',))
        if idx<len(drivers):add('risk_analysis','driver',drivers.iloc[idx],'risk_driver','Scenario × Plant × Product × Week',idx,None,'planning_risk',('allocation_result','capacity_pools'))
    if bundle.investigation:
        s=bundle.investigation
        views=investigation_views(t['allocation'],t['pools'],run_id=m['Run_ID'],scenario=scenario,plant_id=s.plant_id,product_id=s.product_id,week=s.week)
        for name,kind,grain in [('selected_week','inventory','Scenario × Plant × Product × Week'),('shared_capacity','pool','Scenario × Plant × Week'),('observed_signals','driver','Scenario × Plant × Product × Week'),('adjacent_weeks','inventory','Scenario × Plant × Product × Week')]:
            frame('root_cause_evidence',kind,views[name].reset_index(drop=True),'investigation_'+name,grain,'investigation_views',('allocation_result','capacity_pools'))
    if comparison:
        source_rows.update(comparison_metrics=len(comparison['metrics']),comparison_membership=len(comparison['cohort_membership']))
        add('scenario_comparison','comparison_context',comparison['context'],'comparison_context','Comparison',pointer='context',definition='scenario_comparison',upstreams=('allocation_result','capacity_pools','performance_result'))
        metric_rows=list(enumerate(comparison['metrics']))
        metric_rows.sort(key=lambda pair: (pair[1]['Metric_ID']!='Horizon_Service_Level', ['ALL','SELECTED','COMPLEMENT'].index(pair[1]['Cohort_ID']),pair[0]))
        for idx,row in metric_rows:add('scenario_comparison','comparison_metric',row,'comparison_metrics','Comparison',idx,None,'scenario_comparison',('allocation_result','capacity_pools','performance_result'))
        for idx,row in enumerate(comparison['cohort_membership']):add('scenario_comparison','membership',row,'comparison_membership','Comparison',idx,None,'scenario_comparison',('allocation_result',))
    for idx,row in enumerate(report.get('Assumptions',[])):
        add('system_limitations','assumption_reason',row,'run_manifest','Run',pointer=f'Input_Validation.Assumptions.{idx}')
    for idx,text in enumerate(report.get('Warnings',[])):
        add('system_limitations','warning',{'Warnings':text},'run_manifest','Run',pointer=f'Input_Validation.Warnings.{idx}')
    for idx,text in enumerate(m['Limitations']):
        if text not in LIMITATIONS:raise BriefRejected('Unreviewed source limitation text')
        add('system_limitations','limitation',{'Limitations':text},'run_manifest','Run',pointer=f'Limitations.{idx}')
    for section,candidates in rows.items():
        records=[]
        limit=max_records
        if profile=='copilot':
            limit=None  # C1 (Owner decision 2026-12-10): every row; the gateway bounds what one read returns.
            if section=='risk_analysis':
                candidates=sorted(candidates,key=lambda c:{'risk_overview':0,'risk_detail':1}.get(c[0],2))  # Stable.
            candidates=_problem_rows_first(section,candidates)
        for kind,row,artifact,grain,index,pointer,definition,upstreams in candidates[:limit]:
            values={k:value(k,row.get(k)) for k in KINDS[kind]}
            states={k:('UNDEFINED_DENOMINATOR' if any(x in k for x in ['Rate','Utilization','Numerator','Denominator','Value','Delta']) else 'NOT_APPLICABLE' if k in ['Order_Date','Plant_ID',*TIMELINE_DATE_FIELDS] else 'SOURCE_MISSING') for k,v in values.items() if v is None}
            # Optional missing comparison numerators need not be zero denominators.
            if kind=='comparison_metric':
                for k in states:
                    if k in ['Order_Date','Plant_ID','Fulfillment_Basis']:
                        states[k]='NOT_APPLICABLE'
                    elif 'Empty cohort' in values.get('Reason',''):
                        states[k]='EMPTY_SELECTION'
                    elif k.endswith(('Numerator','Denominator')):
                        states[k]='NOT_APPLICABLE'
                    elif 'Zero denominator' in values.get('Reason',''):
                        states[k]='UNDEFINED_DENOMINATOR'
                    elif values.get('Comparability_Status')=='BLOCKED':
                        states[k]='UNSUPPORTED'
                    else:
                        states[k]='SOURCE_MISSING'
            source=provenance(artifact,values,grain,index,pointer,definition,upstreams)
            records.append({'kind':kind,'values':values,'source_ref':source,'value_states':states})
        optional=section in ['root_cause_evidence','scenario_comparison']
        availability='CONDITIONAL' if optional else 'DERIVABLE' if section=='risk_analysis' else 'AVAILABLE'
        reason='Explicit selection not supplied' if optional and not records else 'Bounded existing evidence; no new KPI calculation'
        brief[section]={'availability':availability,'reason':reason,
          'selection':{'Run_ID':'R-1','Scenario':scenario,'total_rows':len(candidates),'returned_rows':len(records),'truncated':len(candidates)>len(records)},
          'records':records,'source_refs':[r['source_ref'] for r in records]}
    bundle.revalidate()
    return DraftBrief(canonical_bytes(brief),bundle,max_records,profile)
