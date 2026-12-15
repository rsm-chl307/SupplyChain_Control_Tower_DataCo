import { useSearchParams } from 'react-router-dom'

/** Global scenario switch kept in the URL (?scenario=), shared by Overview and later pages. */
export function useScenario(scenarios: string[]): [string, (value: string) => void] {
  const [params, setParams] = useSearchParams()
  const wanted = params.get('scenario')
  const current = wanted && scenarios.includes(wanted) ? wanted : scenarios[0]
  const set = (value: string) => setParams((p) => { p.set('scenario', value); return p }, { replace: true })
  return [current, set]
}
