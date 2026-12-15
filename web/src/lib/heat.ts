// Utilization colour scale of ui_shell.capacity_heatmap: domain [0, .7, .9, 1] (clamped, RGB interpolation).
const STOPS: [number, [number, number, number]][] = [
  [0, [0xec, 0xef, 0xf4]], [0.7, [0xf6, 0xdf, 0xa0]], [0.9, [0xee, 0x9a, 0x3a]], [1, [0xc2, 0x36, 0x2b]],
]

export function utilizationColor(value: number | null): string {
  if (value === null) return 'transparent'
  const v = Math.min(Math.max(value, 0), 1)
  for (let i = 1; i < STOPS.length; i++) {
    const [x1, c1] = STOPS[i]
    const [x0, c0] = STOPS[i - 1]
    if (v <= x1) {
      const f = (v - x0) / (x1 - x0)
      const c = c0.map((a, k) => Math.round(a + (c1[k] - a) * f))
      return `rgb(${c[0]}, ${c[1]}, ${c[2]})`
    }
  }
  return 'rgb(194, 54, 43)'
}

export const HEAT_GRADIENT = 'linear-gradient(90deg, #eceff4 0%, #f6dfa0 70%, #ee9a3a 90%, #c2362b 100%)'

/** Position of a utilization on the evenly spaced 4-colour scale (the 0/.7/.9/1 stops become 0/⅓/⅔/1),
 *  so an ECharts visualMap with the same four colours reproduces the Streamlit scale exactly. */
export function heatPosition(value: number | null): number {
  if (value === null) return 0
  const v = Math.min(Math.max(value, 0), 1)
  if (v <= 0.7) return (v / 0.7) / 3
  if (v <= 0.9) return 1 / 3 + ((v - 0.7) / 0.2) / 3
  return 2 / 3 + ((v - 0.9) / 0.1) / 3
}
export const HEAT_COLORS = ['#eceff4', '#f6dfa0', '#ee9a3a', '#c2362b']
