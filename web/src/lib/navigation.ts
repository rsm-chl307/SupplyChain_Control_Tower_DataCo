import { useCallback, useEffect, useLayoutEffect, useRef, type MouseEvent } from 'react'
import { useLocation, useNavigate, useNavigationType, useSearchParams } from 'react-router-dom'

/*
 * One rule for the whole site:
 * - opening something new (a page, a document, a product, a tab) adds a step, so that Back closes it;
 * - a filter only corrects the address (replace), so that Back does not stop at every choice;
 * - a "back to ..." link of a page returns to the step where the person was. It adds no new one,
 *   otherwise the next Back would lead to the page just left.
 */

const TRAIL = 'ct.trail' // address of every step of this browser tab, by its number in the history
const readTrail = (): (string | null)[] => {
  try { return JSON.parse(sessionStorage.getItem(TRAIL) ?? '[]') } catch { return [] }
}
/** The router numbers its steps; a jump to a `#section` has no number. */
const stepNumber = (): number | null => window.history.state?.idx ?? null

/** Record the steps and put the page back where it was scrolled to. Used once, by the page frame. */
export function useStepMemory(viewKey: string) {
  const { pathname, search, key } = useLocation()
  const type = useNavigationType()
  const positions = useRef(new Map<string, number>())
  const previousView = useRef(viewKey)

  useEffect(() => {
    const number = stepNumber()
    if (number === null) return
    const trail = readTrail()
    if (type === 'PUSH') trail.length = Math.min(trail.length, number)
    trail[number] = pathname + search
    sessionStorage.setItem(TRAIL, JSON.stringify(trail))
  }, [pathname, search, key, type])

  useLayoutEffect(() => {
    const known = positions.current
    const wanted = type === 'POP' ? known.get(key) : undefined
    let timer: ReturnType<typeof setTimeout> | undefined
    let triesLeft = 20
    // The content may still be loading, so the page can be too short at first.
    const restore = () => {
      window.scrollTo(0, wanted!)
      triesLeft -= 1
      timer = Math.abs(window.scrollY - wanted!) > 2 && triesLeft > 0 ? setTimeout(restore, 50) : undefined
    }
    if (wanted !== undefined) restore()
    else if (previousView.current !== viewKey) window.scrollTo(0, 0)
    previousView.current = viewKey
    const save = () => { if (timer === undefined) known.set(key, window.scrollY) }
    save()
    window.addEventListener('scroll', save, { passive: true })
    return () => { clearTimeout(timer); window.removeEventListener('scroll', save) }
  }, [key, type, viewKey])
}

/** Go back to the nearest earlier step that matches; without one, open `to` instead of the current step. */
export function useGoUp() {
  const navigate = useNavigate()
  /** How many steps back it is, or null. */
  const find = useCallback((matches: (address: string) => boolean) => {
    const now = stepNumber(), trail = readTrail()
    if (now === null) return null
    for (let n = now - 1; n >= 0; n--) {
      const address = trail[n]
      if (address && matches(address)) return n - now
    }
    return null
  }, [])
  const goUp = useCallback((to: string, matches: (address: string) => boolean = (address) => address === to) => {
    const steps = find(matches)
    if (steps === null) navigate(to, { replace: true })
    else navigate(steps)
  }, [find, navigate])
  /** The same for a link: a normal link that goes back when the person came from there. */
  const linkUp = (to: string, matches?: (address: string) => boolean) => ({
    to,
    onClick: (event: MouseEvent) => {
      const newTab = event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey
      if (newTab) return
      const steps = find(matches ?? ((address) => address === to))
      if (steps === null) return
      event.preventDefault()
      navigate(steps)
    },
  })
  return { goUp, linkUp, stepsTo: find }
}

/** A tab in the address. Opening one is a step; `replace` for a small switch inside a page. */
export function useUrlTab<T extends string>(name: string, allowed: readonly T[], replace = false): [T, (value: T) => void] {
  const [params, setParams] = useSearchParams()
  const wanted = params.get(name) as T
  const current = allowed.includes(wanted) ? wanted : allowed[0]
  const set = (value: T) => {
    if (value === current) return
    setParams((p) => { p.set(name, value); return p }, { replace })
  }
  return [current, set]
}

/** Something that covers the page (menu, large picture, form): Back closes it instead of leaving the page. */
export function useOverlay(name: string): [open: boolean, show: () => void, hide: () => void] {
  const { pathname, search, hash, state } = useLocation()
  const navigate = useNavigate()
  const open = state?.overlay === name
  const show = () => { if (!open) navigate({ pathname, search, hash }, { state: { overlay: name } }) }
  const hide = () => { if (open) navigate(-1) }
  return [open, show, hide]
}
