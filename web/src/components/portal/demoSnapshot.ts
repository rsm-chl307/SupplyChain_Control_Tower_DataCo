/** Small, synthetic display snapshot from web/src/test/fixtures/plan.json.
 *  This is a preview only; no planning calculation or live API data is used here.
 */
export const demoSnapshot = {
  baseline: { atRisk: 15, fulfillment: 0.9772033470748044, bottleneckWeeks: 16, horizonWeeks: 16 },
  constraint: { plant: 'P1', line: 'Running-shoe assembly (P1-FW1)', lineGapShare: 0.8129410871812404,
    weeklyUtilization: [28, 65, 76, 54, 64, 58, 97, 75, 63, 84, 81, 81, 72, 77, 67, 96] },
  changed: { atRisk: 19, fulfillment: 0.876569558809272 },
} as const
