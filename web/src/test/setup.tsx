import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach, beforeEach, vi } from 'vitest'

// jsdom has no canvas: charts render as a labelled placeholder in unit tests (Playwright covers real charts).
vi.mock('../components/charts/EChart', () => ({
  default: ({ ariaLabel }: { ariaLabel: string }) => <div role="img" aria-label={ariaLabel} />,
}))

// Lazy pages and MUI render slower when test files run in parallel; wait up to 10 s for async queries.
configure({ asyncUtilTimeout: 10_000 })

// Most page tests exercise returning visitors; the orientation tests clear a key to check first entry.
beforeEach(() => {
  for (const page of ['overview', 'thisweek', 'risks', 'investigation', 'capacity', 'materials', 'scenarios', 'data', 'settings', 'guide'])
    localStorage.setItem(`ct.pageIntro.v1.${page}`, 'done')
})

afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear() })
window.scrollTo = vi.fn()
