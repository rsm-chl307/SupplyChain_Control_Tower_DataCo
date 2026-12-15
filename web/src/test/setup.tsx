import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom has no canvas: charts render as a labelled placeholder in unit tests (Playwright covers real charts).
vi.mock('../components/charts/EChart', () => ({
  default: ({ ariaLabel }: { ariaLabel: string }) => <div role="img" aria-label={ariaLabel} />,
}))

afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear() })
