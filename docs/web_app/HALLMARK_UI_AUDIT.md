# Hallmark UI Audit — web app (read-only)

**Date:** 2026-12-17 · **Tool:** Hallmark design skill (Nutlope/hallmark, MIT), `audit` verb, app-screen scope
**Target:** `web/src` (45 files) and 6 routes on the local dev server: `/overview`, `/thisweek`, `/scenarios`,
`/risks`, `/materials`, `/data` (extended demo v2, commit `5727011`)
**Status:** report only. No project file was changed. The Owner decides what, if anything, is fixed.

## 1. How it was run

- The skill was installed for this project only (`.claude/skills/hallmark`). It is not installed globally, and its
  edit-time hook was not installed.
- `puppeteer-core` 26.3.0 was installed in a scratch folder and passed in through `HALLMARK_PUPPETEER`, so no global
  package was added.
- The browser was the Playwright headless shell, through a `--no-sandbox` wrapper because the machine runs as root.
  It opened localhost only.
- The scripts were read before they ran. They write only to `.hallmark/` in the scratch folder. Their only network
  access is the pages under test.
- Command:

  ```
  sloplint.mjs web/src --genre modern-minimal --scope app --render --before --url <6 routes>
  ```

- The render tier took 30 screenshots: folds at 1280, 1440 and 1920, plus full pages at 1440 and 375.
- Each finding was then checked against the code and, where needed, in the browser (keyboard focus, the sticky
  table header).
- The Hallmark scope is app screen. Marketing-page gates (hero, fold, word budget, sections) do not apply and were
  skipped.

## 2. Read

- **What the screens are for:** a planner or buyer sees the plan's risk, finds the cause, and decides what to do
  this week.
- **What works and should stay:**
  - one restrained palette, with a single accent and status colours;
  - tabular numerals;
  - tables used before cards;
  - real figures only;
  - clear page titles with one-line purpose statements;
  - the risk alert as each page's opening line.
- **What reads as generated:** a few template habits.
  - middle-dot meta strings (`· P1 · 11,429`);
  - a `⚠` character used as an icon;
  - toasts for effects that are already visible.
- **What is broken:**
  - keyboard focus is barely visible;
  - input borders are too faint;
  - pages scroll sideways on phones.

## 3. Findings

Linter total: 29 FAIL, 13 REFLEX, 3 WARN. After review, the findings fall into the three groups below.

### 3.1 Confirmed: accessibility (matches W4 acceptance: keyboard, contrast)

| # | Gate | Finding | Where | Note |
|---|---|---|---|---|
| A1 | 26a (Floor) | No visible focus ring. MUI shows keyboard focus only as a faint ripple; checked by tabbing to 重新計算 | `web/src/theme.ts` (no focus style); all pages | One theme-level `:focus-visible` outline (≥ 3:1) fixes every page |
| A2 | 40 (Floor) | Outlined input borders are MUI's default `rgba(0,0,0,0.23)`, about 1.7:1 on white, under the 3:1 needed to see the field | `/overview`, `/scenarios`, `/data` (live panel, countermeasures, Data form) | Theme override of the outline colour |
| A3 | 40 (Floor) | The 正常下單 status chip is white on MUI's default `info` blue, 3.86:1 < 4.5:1 | `web/src/components/materials/SupplierSections.tsx:9` | Set `palette.info` in the theme, or use a darker chip colour |
| A4 | 34 (Floor) | Horizontal page scroll on phones. Scroll width 353–397 px at 320 px wide; `/materials` also at 375 px | `/overview`, `/risks`, `/materials`, `/data` | Wide fixed-width controls (for example `minWidth: 340` at `MaterialsPage.tsx:44`) and wide tables. Phone layout was not a W0–W3 goal |

### 3.2 Confirmed: template habits (taste; Owner decision)

| # | Gate | Finding | Where |
|---|---|---|---|
| B1 | 30a (Floor) | `⚠` passed as an icon in the material selector | `web/src/pages/MaterialsPage.tsx:49` (and the root-cause week selector's 「⚠ 未滿足」, from a shared locale string) |
| B2 | 63 (Floor) | Middle dot as a universal separator in meta strings: 13 places in `.tsx`, 28 in locale files | e.g. `web/src/components/copilot/AnswerView.tsx:35,49`; the cause card's 「membrane · P1 · 11,429」; 「執行 … · 合成示範資料」 |
| B3 | 16 (judged) | Toasts for effects that are already visible (the list or results update on screen) | `LivePanel.tsx:54`, `Countermeasures.tsx:231`, `MaterialsPage.tsx:103` |
| B4 | 72 (Reflex) | Text runs to the screen edge on phones (no side gutter at 375 px) | `/overview` |
| B5 | 49b (Reflex), F26, F25 | On phones: the cause-card links wrap, the This week headings wrap to a stub, and tables open with 4–11 columns off-screen | `/overview`, `/thisweek`, `/materials` |

Most locale strings are shared with the Streamlit app (`dashboard/locales`, read-only for the web app). Changing B1
or B2 wording would need either web overrides or an Owner-requested change to both apps.

### 3.3 Dismissed: false positives for MUI, or already known

| Gate | Finding | Why dismissed |
|---|---|---|
| 26b | "no `:active` / `:disabled` styling anywhere" | MUI styles these through `.Mui-disabled` classes and the ripple, not pseudo-classes in our source |
| 56 | "two sticky `top:0` elements" (app bar + table/grid header) | The table and grid headers stick inside their own scroll container (`TableContainer maxHeight: 420`, DataGrid scroller), not against the page |
| 62 | 「93% / 40% of the text hidden after load」 on `/data`, `/scenarios` | Collapsed accordions (optional files, assumptions, all KPI columns). That is disclosure, not a reveal animation |
| 73 | "text painted under another element" on `/materials`, `/risks`, `/thisweek` | Cells under sticky headers and pinned columns inside scroll containers. Not seen in the full-page screenshots |
| 72 | "text crowds the edge of its box" (DataGrid `right -32 … -91px`) | The grids scroll sideways inside their card. This is the known W3 review point "tables wider than the page" |

## 4. Recommendation

- **Polish depth only**, if anything. The brand (`TOKENS` kept identical to Streamlit, SCOPE §9 Q11), the layout,
  the ECharts charts and every word stay.
- **Fix now (in W4 acceptance):** A1–A3. They are small theme-level changes (`web/src/theme.ts` and one chip
  colour), they touch no business logic, and they close the keyboard and contrast items of acceptance §7.
- **Owner decision:**
  - A4 and B4–B5 (phone layout: in scope or not);
  - B1–B3 (template punctuation, toasts; B1 and B2 touch shared Streamlit wording).
- **Not recommended:** a Hallmark `restyle` or `full` redesign. It would replace the kept brand and diverge from
  Streamlit before parity acceptance.

## 5. Artefacts

The Hallmark record and screenshots are in the session scratch folder (temporary): `.hallmark/before.txt`,
`before.json` and 30 PNGs. A re-run with the command in §1 reproduces them.
