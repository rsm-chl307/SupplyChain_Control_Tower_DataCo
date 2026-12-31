import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

const LOOK_EVERY_MS = 100
const WAIT_MS = 8000
const MARK_MS = 2600 // a little longer than the animation in index.css

/**
 * After the Copilot has opened a page: scroll to the element with `data-view-focus` and mark it for a moment.
 * It waits until the page has its data, so that it never marks the product or plant that was shown before.
 */
export function useViewFocus() {
  const { state } = useLocation()
  const client = useQueryClient()
  const type = useNavigationType()
  // Back and reload return to where the person was on the page (useStepMemory), without marking again.
  const focus = type === 'POP' ? undefined : (state as { viewFocus?: number } | null)?.viewFocus
  useEffect(() => {
    if (!focus) return
    let marked: Element | null = null
    let end = 0
    const start = Date.now()
    const look = window.setInterval(() => {
      const loading = client.isFetching({ predicate: (query) => query.queryKey[0] !== 'copilot' }) > 0
      const element = document.querySelector('main [data-view-focus]')
      if (Date.now() - start > WAIT_MS) window.clearInterval(look)
      if (loading || !element) return
      window.clearInterval(look)
      marked = element
      const calm = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      element.scrollIntoView?.({ behavior: calm ? 'auto' : 'smooth', block: 'start' })
      element.classList.add('view-focus')
      end = window.setTimeout(() => element.classList.remove('view-focus'), MARK_MS)
    }, LOOK_EVERY_MS)
    return () => {
      window.clearInterval(look)
      window.clearTimeout(end)
      marked?.classList.remove('view-focus')
    }
  }, [focus, client])
}
