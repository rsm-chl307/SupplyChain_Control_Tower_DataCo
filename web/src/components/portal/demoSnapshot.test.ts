import { describe, expect, it } from 'vitest'
import fixture from '../../test/fixtures/plan.json'
import { demoSnapshot } from './demoSnapshot'

describe('portal synthetic snapshot', () => {
  it('matches the current validated demo results', () => {
    const baseline = fixture.overview_Baseline
    const changed = fixture.overview_Combined_Stress
    expect(demoSnapshot.baseline.atRisk).toBe(baseline.alert.n)
    expect(demoSnapshot.baseline.bottleneckWeeks).toBe(baseline.alert.plant.weeks)
    expect(demoSnapshot.baseline.horizonWeeks).toBe(baseline.alert.plant.total)
    expect(demoSnapshot.baseline.fulfillment).toBe(baseline.tiles[0].value)
    expect(demoSnapshot.constraint.plant).toBe(baseline.alert.plant.plant)
    expect(demoSnapshot.constraint.line).toBe(baseline.causes.lead.item)
    expect(demoSnapshot.constraint.lineGapShare).toBe(baseline.causes.lead.share)
    expect(demoSnapshot.constraint.weeklyUtilization).toEqual(baseline.heatmap.filter((cell) => cell.Plant_ID === 'P1')
      .map((cell) => Math.round(cell.Capacity_Utilization * 100)))
    expect(demoSnapshot.changed.atRisk).toBe(changed.alert.n)
    expect(demoSnapshot.changed.fulfillment).toBe(changed.tiles[0].value)
  })
})
