import { useQuery } from '@tanstack/react-query'
import { spec, SpecError } from '../../api/specguard'

export const ACCOUNT = ['sg', 'account']
export const OPTIONS = ['sg', 'options'] // for a new material; depends on who is signed in
/** Null: this service has no accounts (older version, or the administrator password). */
export function useAccount(enabled: boolean) {
  return useQuery({ queryKey: ACCOUNT, enabled, staleTime: Infinity, retry: false,
    queryFn: () => spec.account().catch((e: unknown) => { if (e instanceof SpecError && e.code !== 'network') return null; throw e }) })
}
