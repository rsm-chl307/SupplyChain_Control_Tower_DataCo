# Supply Chain Scenario Planning & Decision Support (with AI Copilot)

> **Status (2026-12-11):** The current product is a Streamlit scenario-planning decision-support app with an optional AI Copilot. The original Power BI Control Tower is kept below as [Legacy: Power BI Control Tower (v1)](#legacy-power-bi-control-tower-v1). The most complete, up-to-date feature description (Traditional Chinese) is [docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md](docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md).

A **scenario-based supply chain planning decision-support prototype**. It answers one question with explainable, reproducible rules: *if demand or capacity changes, which products, plants and weeks get into trouble — and why?*

It is **not** a production APS, an ERP replacement, a real-time production scheduling system or an enterprise optimization platform. It analyses and explains; it does not make decisions or place orders. Demo data is synthetic.

---

## What the app does

- **Control-tower overview** — risk headline, KPI cards (fulfillment, production coverage, capacity utilization, ending backlog, lost sales), plant × week capacity heatmap (click a cell to open the root-cause view), top risks and a side-by-side scenario stress test.
- **Sequential planning engine (`sequential_v1`)** — week-by-week planning with workload (EqWU) capacity shared per Scenario × Plant × Week, inventory and backlog carry-forward, and a backlog or lost-sales policy for unmet demand. Same input, same output.
- **Four standard scenarios** — `Baseline`, `Demand_Surge`, `Capacity_Disruption`, `Combined_Stress`, with adjustable demand change and capacity-reduction parameters in the UI.
- **Risk analysis and root cause** — product risk (At Risk / Watch / Healthy), product dashboard, plant bottlenecks, scenario risk, and a root-cause investigation that shows who consumed the plant's capacity in that week.
- **Scenario trade-off comparison (WP2)** — compare two scenarios by fixed priority cohorts, with an explicit comparability status per metric.
- **Data upload and readiness** — upload your own planning CSVs, map your column names, classify order statuses, and get a READY / BLOCKED readiness check before planning.
- **CSV exports** — KPI results, allocation detail, run records and investigation evidence.
- **Bilingual UI** — Traditional Chinese (default) and English, with a built-in user guide.
- **AI Copilot (optional decision-support layer)** — ask questions in plain language about the current plan. The Copilot uses tool calling over a validated Planning Brief; every number in an answer is checked against the planning results by code; content that cannot be verified is removed (the answer is marked partial) or the question is safely refused. Locally it runs with an offline Fake provider by default (no API key needed). The AI layer sits outside the planning engine and never changes engine logic or business rules.

Frozen allocation rules (unchanged): Net Demand = max(Scenario Demand − Beginning Inventory, 0); priority order Planning_Priority DESC, Net Demand DESC, Product Card Id ASC; capacity shared at Scenario × Plant × Week. See [AGENTS.md](AGENTS.md).

---

## Run locally

Python 3.12 is used for development (the repository's virtual environment is `.venv312`).

```bash
python3.12 -m venv .venv312
.venv312/bin/pip install -r requirements.txt -r requirements-test.txt
.venv312/bin/python -B -m streamlit run dashboard/scenario_planning_app.py
```

Open the local URL printed in the terminal (usually http://localhost:8501). On first open the app loads a synthetic demo plan automatically.

### Run the tests

```bash
.venv312/bin/python -B -m unittest discover -s tests
```

### Command-line planning (source-independent)

Two primary modes, SYNTHETIC_DEMO and USER_DATA, feed the same workload allocation, inventory/backlog, scenario, validation and KPI engine. DataCo and its monitoring artifacts are optional references.

    python -B -m src.run_planning --sequential-config examples/planning/synthetic_demo/config.json --output-dir tmp/planning_source_runs
    python -B -m src.run_planning --sequential-config examples/planning/user_data/config.json --validate-inputs
    python -B -m src.run_planning --sequential-config examples/planning/user_data/config.json --output-dir tmp/planning_source_runs

[CSV contracts and import instructions](docs/planning_csv_inputs.md) · [Runnable examples](examples/planning/README.md) · [CSV templates](examples/planning/templates)

The synthetic demo reproduces the existing fixture without DataCo files. The user example has custom field names and string IDs, including 001. Optional missing inputs require explicit labeled assumptions; unknown demand never becomes zero.

The optional DataCo configuration uses the owner-approved COMPLETE/CLOSED/PROCESSING whitelist, excludes canceled/fraud and other statuses by default, and uses separate synthetic opening stock rather than replaying historical replenishment. These rules belong to that reference configuration, not the common engine.

---

## Deployment

A portfolio demo is deployed on Streamlit Community Cloud from a separate Demo repository built from this codebase. See [docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_ACCEPTANCE_ASSESSMENT.md](docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_ACCEPTANCE_ASSESSMENT.md) for the deployment and acceptance record.

---

## Key documents

| Document | What it covers |
| --- | --- |
| [Features and demo guide (zh-TW)](docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md) | Current feature inventory, demo script, limitations (most authoritative) |
| [AGENTS.md](AGENTS.md) | Development rules and frozen business rules |
| [ai_agent_implementation_spec.md](ai_agent_implementation_spec.md) | Original implementation specification and addenda |
| [Developer notes](docs/scenario_planning/developer_notes.md) · [Project journal](docs/scenario_planning/project_journal.md) | Implementation record |
| [Product capability catalog (EN)](docs/PRODUCT_CAPABILITY_CATALOG_EN.md) · [User guide (EN)](docs/USER_GUIDE_EN.md) | Engine capabilities, metrics and step-by-step usage (also in zh-TW) |
| [Planning CSV inputs](docs/planning_csv_inputs.md) | Input data contracts |
| [Real-AI roadmap, Stage 8](docs/ai_copilot/real_ai_roadmap/stage_8/) | Copilot Cloud deployment, evaluation and acceptance |

---

## Legacy: Power BI Control Tower (v1)

> This section describes the project's original deliverable, a Power BI monitoring dashboard (`dashboard/supply_chain_control_tower.pbix`). It is the legacy predecessor of the current Streamlit app, kept for history. It is not maintained as part of the current product.

### Project Overview

Supply chain teams often monitor demand, inventory, production capacity, and service performance in separate reports. This project combines these operational signals into a single decision-support dashboard.

The dashboard follows a business-oriented analytical flow:

Executive Overview  
↓  
Demand Driver Analysis  
↓  
Inventory Risk Analysis  
↓  
Capacity Utilization Analysis  
↓  
Service Risk Root Cause Analysis  

The final page connects service-risk events with their underlying inventory and capacity conditions, helping users move from identifying a problem to understanding its likely driver.

---

### Business Questions

This dashboard is designed to answer the following questions:

- What is the current overall operational risk level?
- Which products are driving weekly demand?
- Which products have the fastest demand growth?
- Which products have insufficient inventory coverage?
- Which plants are approaching critical capacity utilization?
- Which products and plants have the highest service risk?
- Are service risks primarily driven by inventory shortages, capacity constraints, or both?

---

### Dashboard Pages

#### 1. Executive Overview

Provides a high-level view of supply chain performance and operational risk.

Key metrics include:

- Capacity Utilization
- Capacity Alerts
- Inventory Alerts
- Service Risk Events
- Executive Risk Score
- Weekly Executive Risk Trend

![executive overview](image/excutive_summary-1.png)

---

#### 2. Demand Driver Analysis

Identifies products that contribute the most to demand and products with the fastest demand growth.

Key visuals include:

- Latest Week Top Demand Drivers
- Fastest Growing Products
- Weekly Demand Trend
- Product Detail Table

![demand driver analysis](image/demand_driver_analysis.png)

---

#### 3. Inventory Risk Analysis

Monitors inventory coverage and identifies products that may fall below safety-stock levels.

Key metrics include:

- Days of Inventory (DOI)
- Safety Stock Days
- Coverage Ratio
- Inventory Status
- Reorder Risk

Key visuals include:

- Historical Inventory Risk Trend
- Inventory Status Distribution
- Inventory Coverage Ratio by Product
- Inventory Risk Detail Table

![inventory risk analysis](image/inventory_risk_analysis.png)

---

#### 4. Capacity Utilization Analysis

Evaluates whether plant capacity can support current demand levels.

Key metrics include:

- Weekly Demand
- Weekly Capacity
- Available Capacity
- Capacity Utilization
- Capacity Status

Capacity status is categorized as:

- Critical
- Warning
- Normal

Key visuals include:

- Historical Capacity Utilization Trend
- Plant Status Distribution
- Plant Utilization Comparison
- Plant Capacity Detail Table

![capacity utilization anlaysis](image/capacity_utilization_anlaysis.png)

---

#### 5. Service Risk Root Cause Analysis

Highlights service-risk events and connects them to potential operational drivers.

Key metrics include:

- Service Alert
- Service Risk Score
- Risk Driver
- Inventory Status
- Capacity Status

Key visuals include:

- Weekly Service Risk Alerts
- Service Risk Driver Distribution
- High Service Risk Detail Table
- Highest-Impact Service Risk Products

![service risk](image/service_risk.png)

---

### Key KPI Definitions

| KPI | Definition |
|---|---|
| Weekly Demand | Total product demand within a plant-week |
| Capacity Utilization | Weekly Demand / Weekly Capacity |
| DOI | Inventory available expressed as days of demand coverage |
| Coverage Ratio | DOI / Safety Stock Days |
| Inventory Alert | Indicates whether inventory is below the defined safety-stock threshold |
| Capacity Alert | Indicates whether capacity utilization exceeds a defined threshold |
| Service Alert | Indicates a high-risk service event |
| Service Risk Score | Composite score used to prioritize service-risk events |
| Risk Driver | Primary operational driver associated with service risk, such as Inventory, Capacity, or Inventory + Capacity |

---

### Data Structure

The project uses weekly simulated supply-chain data at the product, plant, and date level.

The primary analytical grain is:

`Product × Plant × Week`

Main datasets include:

- `capacity_utilization_weekly.csv`
- `dashboard_root_cause_summary.csv`
- `executive_dashboard_summary.csv`
- `inventory_risk_weekly.csv`
- `service_risk_weekly.csv`
- `top_product_driver_weekly.csv`

---

### Tools Used

- **Python**
  - Pandas
  - NumPy

- **Power BI**
  - Data modeling
  - DAX calculated columns and measures
  - Interactive slicers and visual interactions
  - Conditional formatting

- **Data Pipeline**
  - CSV-based data preparation and dashboard integration

---

### Analytical Design Decisions

Several design choices were made to ensure that metrics are interpreted correctly:

- Alert fields are aggregated using `SUM` because they represent event counts or binary indicators.
- Ratio-based metrics such as Capacity Utilization, DOI, Coverage Ratio, and Demand Growth are displayed using `AVERAGE` in charts and are not summed.
- Trend charts are intentionally disconnected from the date slicer so users can view historical patterns while analyzing a selected week.
- Current-week visuals, including ranking charts, distribution charts, and detail tables, are connected to the date slicer.
- Service Risk Root Cause Analysis filters detail views to high-risk service events only.
- Products and plants are ranked by risk severity to prioritize operational attention.

---

### Legacy Repository Structure (v1 files only)

```text
├── data/processed/
│   ├── capacity_utilization_weekly.csv
│   ├── dashboard_root_cause_summary.csv
│   ├── executive_dashboard_summary.csv
│   ├── inventory_risk_weekly.csv
│   ├── service_risk_weekly.csv
│   └── top_product_driver_weekly.csv
│
├── notebooks/            (01_data_modeling … 05_dashboard_dataset)
│
├── dashboard/
│   └── supply_chain_control_tower.pbix
│
├── image/
│   ├── excutive_summary-1.png
│   ├── demand_driver_analysis.png
│   ├── inventory_risk_analysis.png
│   ├── capacity_utilization_anlaysis.png
│   └── service_risk.png
```

### How to Open the Legacy Power BI File

1. Clone this repository.

2. Open the Power BI file located in the `dashboard/` folder.

3. If prompted, update the data source paths to point to the CSV files in the `data/processed/` folder.

4. Refresh the data model.

5. Use the date slicer to explore weekly operational conditions.

---

### Example Insights Enabled by the Dashboard

The dashboard can help users identify scenarios such as:

- A plant operating at critical utilization while supporting high-demand products.
- A product with low inventory coverage and elevated service risk.
- Service-risk events primarily driven by combined inventory and capacity constraints.
- High-demand products that should be prioritized for replenishment or capacity reallocation.
- Plants that may require workload balancing or capacity expansion.

---

### Limitations and Future Improvements

This project uses simulated data and simplified business rules. Future improvements could include:

- Incorporating actual production schedules and lead times.
- Adding supplier reliability and transportation disruption indicators.
- Adding forecast accuracy metrics.
- Introducing scenario analysis for demand surges or capacity disruptions.
- Creating automated alerts through Power BI Service.
- Adding drill-through pages for product- or plant-level investigation.
- Adding cost and revenue impact estimates for service-risk events.
---

## Author

Chen-Fan Lee

---

## Disclaimer

This is a portfolio prototype for analytical demonstration. The default demo datasets are synthetic. The public DataCo Smart Supply Chain dataset is used only as an optional reference configuration, combined with simulated assumptions (for example inventory and capacity). Results are not production planning advice.
