# UI/UX backlog

Items deferred from the UI/UX redesign (U1–U5, 2026-12-03). Each needs an Owner decision before work starts (plan §6, iteration limit).

| # | Item | Source | Notes |
|---|---|---|---|
| 1 | Prose above the fold over 40 words on desktop Risks, Data, Copilot and Scenarios | U5 acceptance §7.3 | **Partly done 2026-12-14** (docs/planner_buyer_usability/SCOPE.md WP-6): long captions on Data, Scenarios and Risks moved into "ⓘ About this" tooltips; live-panel caption moved into a tooltip |
| 2 | One AI notice on the Copilot page instead of two (demo-scope note and "AI can make mistakes") | U3 | Stage 8 tests assert both texts; merging changes those tests |
| 3 | Engine `Risk_Reason` text is English in the zh-TW view | U2 | **Done 2026-12-04:** `dashboard/risk_text.py` translates Risk_Reason and Risk_Signals phrase by phrase for display (443 distinct texts from both demos checked, none left untranslated); engine values, exports and the AI brief keep the English text |
| 4 | Chart colors in dark mode are fixed hex values | U2 | Readable in the U5 screenshots; a theme-aware palette is optional |
| 5 | Live check that every suggested Copilot question passes validation | U3 | Needs an Owner-authorized live API run |
| 6 | Run ID shown in the run caption | U5 acceptance §7.4 | Kept for traceability; could move into a help tooltip |
| 7 | Primary action on Scenarios and Risks | U5 acceptance §7.8 | Overview now has one (Ask Copilot card); the other two pages have no natural primary action |
| 8 | Per-KPI status pills on Overview ("Critical", "At limit", …) as in the style preview | Owner review 2026-12-03 | Needs approved thresholds: a new business rule |
| 9 | Latest Copilot answer shown on Overview (chat card in the style preview) | Owner review 2026-12-03 | The card currently hands questions to the Copilot page |
