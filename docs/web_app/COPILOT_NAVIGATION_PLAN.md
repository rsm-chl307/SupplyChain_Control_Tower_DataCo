# Plan: the Copilot opens the page that belongs to an answer

Date: 2026-12-30. Status: **N0 to N4 are built on the branch `docs/copilot-evaluation-standard`;
not published (§7).** Owner request: a user who asks the Copilot
should see the matching page without searching for it.

## 1. Assessment

**Feasible, without an extra AI call.** The page can be chosen by code from what the answer already carries.

| Needed | State today |
|---|---|
| Which data the answer used | Present: verified facts with section, scenario, product, plant and week |
| A URL for each view | Mostly present: `scenario`, `product`, `plant`, `week`, `line`, `material`, `supplier`, `range` |
| A safe way back | Present: `withReturn` / `safeReturnPath` allow only in-app paths |
| Copilot stays open after the jump | **Missing.** The panel is part of `/overview` and closes when the page changes |
| Conversation survives a change of scenario | **Missing.** The panel follows `?scenario=`, and the server keeps one chat per scenario |
| Some views by URL | **Missing:** the tabs in `/materials`, optional sections, scroll and highlight |

**Prototype (free).** A first rule set was applied to the 120 stored answers of regression run 2. By one reading,
99 targets were reasonable and 21 need better rules: 7 wrong page, 6 where the page should not have changed, 8 with
the scenario missing because the answer also read Baseline. No case with one wrong product or plant was seen. This is
a development figure on known answers, not a score.

## 2. Behaviour

The plan as approved. §7 lists where the built version differs.

1. The answer is checked as today. Only then does the page change.
2. The Copilot is a panel at the right side on every plan page (a drawer on a phone).
3. The panel shows: "Opened: Product risk, Road Running Shoe, Combined stress" and **Back**.
4. A switch **Open pages automatically** (default on, stored in the browser). When it is off, the same target is a button.

The page does **not** change when:
- the answer is a definition, has no data, or was refused; for supplier, material or lead-time questions the panel
  offers a button to `/materials`, because the Copilot cannot read that data;
- the answer is a what-if: no page shows that simulation;
- no single target is clear: then up to three buttons;
- the user changed the page, or has started to type or edit, after asking.

## 3. Rules for the target

Code decides, never the model: the model writes no link, and the server returns only a page id and identifiers that
exist in the plan.

| Answer is about | Page |
|---|---|
| one product | `/risks?product=` |
| one product, one plant and one week, with a question about the cause | `/investigation?plant=&product=&week=` |
| several products | `/risks` |
| one or several plants, capacity | `/capacity?plant=` |
| two or more scenarios compared | `/scenarios` |
| totals of the plan | `/overview` |

- **Scenario:** the one named in the question, then the only non-Baseline scenario that was read, then the active one.
  The existing question reader does not recognise the Chinese scenario names, so a small name table is needed.
- **Page before entity:** the asked metric decides between capacity and risk when both products and plants are cited.

## 4. Work packages

| WP | Content | Files | Accepted when |
|---|---|---|---|
| N0 | Make the Copilot what-if use the line and material engine (§5) | `src/ai_copilot/local_whatif.py`, `src/synthetic_context.py`, `src/run_planning.py`, `api/copilot/service.py` | Baseline of the what-if equals the published Baseline; P1 at 0.8 equals `Capacity_Disruption` |
| N1 | `view_target` in the answer payload | new `api/copilot/navigation.py`, `api/copilot/service.py`, `web/src/api/copilot.ts` | Expected target written for all 120 questions first; at least 114 right, no wrong product, plant or scenario |
| N2 | Copilot panel on every plan page; the conversation keeps its own scenario | `AppShell.tsx`, `CopilotPanel.tsx`, `OverviewPage.tsx` | Conversation, a running question and typed text survive a page change |
| N3 | Automatic opening, Back, switch, the stop rules of §2 | `CopilotPanel.tsx`, new `useCopilotNavigation.ts`, locales | Web tests for each rule; browser Back works |
| N4 | Tabs by URL; scroll to and mark the product, plant or week | `MaterialsPage.tsx`, `RisksPage.tsx`, `PlantTab.tsx`, `InvestigationTab.tsx` | Old links still work; the mark is also given as text |

Order: N0, N1, N2, N3, N4. N1 to N3 give the requested function; N4 makes it precise. N2 is the largest change.

**Cost:** no paid call for development or tests. The answer text and the checks stay the same in N1 to N4, so they need
no new regression run. N0 changes what-if answers on plans with lines; the paid check should therefore come after it.

**Release:** API and page together, with the priority change. An older page ignores the new field.

## 5. Finding: what-if contradicts the page (repaired in N0)

The page opens with `synthetic_enterprise`, which has production lines and materials. The Copilot simulator uses the
simple planner without them. Measured on 2026-12-30:

| | Fulfillment | Ending backlog | Plant-weeks short |
|---|---|---|---|
| Published Baseline | 97.72 % | 17,496 | 38 |
| Baseline inside the what-if | 100.00 % | 0 | 0 |
| Published `Capacity_Disruption` (P1 at 0.8) | 90.99 % | 69,143 | 38 |
| Copilot what-if, P1 at 0.8, demand 1.0 | 99.94 % | 476 | 5 |

- The number check cannot find this: the answer repeats the simulator correctly.
- The regression cannot find it: it uses `synthetic_realistic`, which has no lines.
- The standard (§11) requires that an answer does not hide the approximation. No such text was found in the Copilot
  code or the page texts.
- 20 of the 200 official questions are what-if questions on `synthetic_enterprise`; their key must use the full engine.
- The published run does not hold all line inputs (for example the bill of materials), so the trusted context must also
  receive them. If that is not possible for a plan, the what-if must be refused or clearly marked as simplified.

## 6. Risks

| Risk | Answer |
|---|---|
| The page jumps while the user reads | Stop rules, Back, switch |
| Wrong page looks like a wrong answer | Expected targets first; no jump when unclear |
| Conversation seems lost after a change of scenario | N2 separates the scenario of the page from that of the conversation |
| Two scenarios on the screen | The panel always names the scenario of the answer |

## 7. Result

The Owner approved N0 to N4 on 2026-12-30, with one condition: the user experience is the acceptance criterion, not
only the task list.

| WP | Result |
|---|---|
| N0 (`3223760`) | The what-if uses the line and material engine. It equals the published Baseline, and at P1 0.8 the published `Capacity_Disruption`, also after a recalculation |
| N1 (`ed17b2d`) | 120 of 120 expected targets on the answers of run 2. On the different answers of run 1: 114 of 120. Both sets were used to improve the rules, so these are development figures, not a score |
| N2 | A header button on the seven plan pages opens the panel: beside the page on a desktop, over the page on a phone |
| N3 | Automatic opening, Back, the switch and the stop rules |
| N4 | `/materials?tab=supply`, `/scenarios?metric=backlog`, `/overview?show=weekly`, `/capacity?week=`; the page scrolls to the subject and marks it for a moment; the week is also given as text |

**Different from the plan**
- A ranked answer opens its first item and offers the others as buttons. The plan had only buttons.
- A follow-up question keeps the subject of the conversation.
- There is one conversation per plan and role, no longer one per scenario. A question about another scenario stays in it.
- The default scenario follows the page until the first question, then stays; one tap takes over that of the page.
- On a phone the panel folds into a bar at the bottom after it has opened a page, so that the page is visible.
- The card with the opened page is above the answer, and the newest question is at the top of the panel.
- The Copilot section of the overview is gone; the panel replaces it.
- `POST /api/copilot/prepare` checks the plan data while the user is still typing. That check took about 17 s
  on the development machine and used to start with the question. It calls no AI and costs nothing.

**Checked** in Chromium with a scripted model in place of the AI: 1440 and 1280 px dark, 1920 px light, phone 390 px
light. Real AI answers have not been seen in the new panel yet.
