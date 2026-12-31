import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import type { ViewLink } from '../../api/copilot'
import { withReturn } from '../../lib/contextLinks'
import { useLabels } from '../../lib/labels'
import { useGoUp } from '../../lib/navigation'

const AUTO_KEY = 'ct.copilot.autoOpen'
function savedAuto() {
  try { return localStorage.getItem(AUTO_KEY) !== 'off' } catch { return true }
}

/** Opens the page of an answer, knows whether it is on screen, and goes back to the page before it. */
export function useCopilotNavigation() {
  const navigate = useNavigate()
  const { goUp } = useGoUp()
  const { pathname, search } = useLocation()
  const here = `${pathname}${search}`
  const [auto, setAutoState] = useState(savedAuto)
  const [back, setBack] = useState<string | null>(null)
  // The answer arrives later: it needs the page of that moment, not of the moment of the question.
  const latest = useRef(here)
  const autoNow = useRef(auto)
  useEffect(() => { latest.current = here }, [here])

  const setAuto = (on: boolean) => {
    setAutoState(on)
    autoNow.current = on
    try { localStorage.setItem(AUTO_KEY, on ? 'on' : 'off') } catch { /* the choice still holds for this visit */ }
  }
  const isHere = (link: ViewLink, at = here) => {
    const [path, query] = at.split('?')
    const params = new URLSearchParams(query)
    return path === `/${link.page}` && Object.entries(link.params).every(([key, value]) => params.get(key) === value)
  }
  const open = (link: ViewLink) => {
    const from = latest.current
    if (!isHere(link, from)) setBack(from)
    // The state asks the page to scroll to the subject and to mark it for a moment (useViewFocus).
    void navigate(withReturn(`/${link.page}?${new URLSearchParams(link.params)}`, from), { state: { viewFocus: Date.now() } })
  }
  const goBack = () => {
    if (back) goUp(back)
    setBack(null)
  }
  return { auto, setAuto, back, isHere, open, goBack, currentPage: () => latest.current, opensPages: () => autoNow.current }
}
export type CopilotNavigation = ReturnType<typeof useCopilotNavigation>

/** "Product risk · Performance T-Shirt · Combined stress": the page and what it shows. */
export function useViewLabel() {
  const { t, scenario } = useLabels()
  return (link: ViewLink) => [t(`web.copilot.view.${link.page}`), link.name, link.page !== 'scenarios' && scenario(link.params.scenario),
    link.params.week && t('web.copilot.view.week', { week: link.params.week })].filter(Boolean).join(' · ')
}
