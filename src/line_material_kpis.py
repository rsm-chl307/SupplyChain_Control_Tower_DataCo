"""KPIs added by the enterprise realism phase (SCOPE §4.6); no file I/O.

Material_Availability_Rate   sum(min(required, material-feasible)) / sum(required)
Line_Production_Utilization  production hours / available line hours
Line_Changeover_Utilization  changeover hours / available line hours (= Changeover_Loss_Pct)
Unmet_*_Qty                  production shortfall split by Binding_Constraint
Planned_PO_Count             planned purchase orders in the horizon
Past_Due_Release_Count       needs whose order release week falls before the horizon
"""

from __future__ import annotations

import numpy as np
import pandas as pd

REASON_COLUMNS = {"MATERIAL": "Unmet_Material_Qty", "LINE_CAPACITY": "Unmet_Line_Capacity_Qty",
                  "CHANGEOVER": "Unmet_Changeover_Qty", "DEMAND_EXCEEDS_AVAILABLE": "Unmet_Other_Qty"}


def calculate_line_material_kpis(result: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per Scenario and per Scenario × Plant."""
    states, lines = result["states"], result["lines"]
    planned, past_due = result["planned_pos"], result["past_due_releases"]
    records = []
    for level, keys in [("Scenario", ["Scenario"]), ("Scenario × Plant", ["Scenario", "Plant_ID"])]:
        for values, group in states.groupby(keys, sort=True):
            values = values if isinstance(values, tuple) else (values,)
            identity = dict(zip(keys, values))

            def select(frame: pd.DataFrame) -> pd.DataFrame:
                for key, value in identity.items():
                    frame = frame[frame[key].eq(value)]
                return frame

            line_group = select(lines)
            required = float(group.Required_Production_Qty.sum())
            feasible = float(np.minimum(group.Required_Production_Qty, group.Material_Feasible_Qty).sum())
            available = float(line_group.Available_Hours.sum())
            record = {
                "Aggregation_Level": level, "Scenario": identity["Scenario"], "Plant_ID": identity.get("Plant_ID"),
                "Material_Availability_Rate": feasible / required if required else np.nan,
                "Available_Line_Hours": available,
                "Production_Hours": float(line_group.Production_Hours.sum()),
                "Changeover_Hours": float(line_group.Changeover_Hours.sum()),
                "Changeovers": int(line_group.Changeovers.sum()),
                "Line_Production_Utilization": float(line_group.Production_Hours.sum()) / available if available else np.nan,
                "Line_Changeover_Utilization": float(line_group.Changeover_Hours.sum()) / available if available else np.nan,
                "Constrained_Line_Weeks": int(line_group.Line_Constrained.sum()),
                "Unmet_Production_Qty": float(group.Unmet_Production_Qty.sum()),
                "Planned_PO_Count": len(select(planned)),
                "Past_Due_Release_Count": len(select(past_due)),
            }
            reasons = group.groupby("Binding_Constraint").Unmet_Production_Qty.sum()
            for reason, column in REASON_COLUMNS.items():
                record[column] = float(reasons.get(reason, 0.0))
            records.append(record)
    frame = pd.DataFrame(records)
    frame["Changeover_Loss_Pct"] = frame.Line_Changeover_Utilization
    return frame
