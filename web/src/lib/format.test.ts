import { describe, expect, it } from 'vitest'
import { formatPoints, formatQuantity, formatRatio, formatSignedQuantity, shortWeek } from './format'

// Expected strings are what dashboard/ui_shell.py produces for the same values.
describe('format (parity with ui_shell)', () => {
  it('quantities', () => {
    expect(formatQuantity(17496.431120087553)).toBe('17,496.4')
    expect(formatQuantity(11900)).toBe('11,900')
    expect(formatQuantity(0)).toBe('0')
    expect(formatQuantity(null)).toBe('—')
    expect(formatQuantity(Number.NaN)).toBe('—')
  })
  it('ratios and points', () => {
    expect(formatRatio(0.9772033470748044)).toBe('97.7%')
    expect(formatRatio(1)).toBe('100.0%')
    expect(formatPoints(-0.0266968984948713)).toBe('-2.7 pp')
    expect(formatPoints(0)).toBe('+0.0 pp')
    expect(formatPoints(0.1)).toBe('+10.0 pp')
  })
  it('signed quantities and weeks', () => {
    expect(formatSignedQuantity(24288.499666303996)).toBe('+24,288.5')
    expect(formatSignedQuantity(-5)).toBe('-5')
    expect(formatSignedQuantity(0)).toBe('+0')
    expect(shortWeek('2017-04-23')).toBe('04/23')
  })
})

import { heatPosition, utilizationColor } from './heat'
describe('heat scale', () => {
  it('keeps the Streamlit stops', () => {
    expect(heatPosition(0.7)).toBeCloseTo(1 / 3)
    expect(heatPosition(0.9)).toBeCloseTo(2 / 3)
    expect(heatPosition(1.4)).toBeCloseTo(1)
    expect(utilizationColor(0.7)).toBe('rgb(246, 223, 160)')
  })
})
