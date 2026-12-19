import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom has no canvas: charts render as a labelled placeholder in unit tests (Playwright covers real charts).
vi.mock('../components/charts/EChart', () => ({
  default: ({ ariaLabel }: { ariaLabel: string }) => <div role="img" aria-label={ariaLabel} />,
}))

// Lazy pages and MUI render slower when test files run in parallel; wait up to 10 s for async queries.
configure({ asyncUtilTimeout: 10_000 })

afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear() })
window.scrollTo = vi.fn()
