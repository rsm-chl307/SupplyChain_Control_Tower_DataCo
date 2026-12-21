const ALLOWED = new Set(['overview', 'thisweek', 'risks', 'investigation', 'capacity', 'materials', 'scenarios', 'data'])

/** Keep only an in-app analytical origin. Never treat `from` as an external redirect. */
export function safeReturnPath(value: string | null): string | null {
  if (!value || !value.startsWith('/') || value.startsWith('//')) return null
  try {
    const url = new URL(value, 'https://control-tower.invalid')
    if (url.origin !== 'https://control-tower.invalid' || !ALLOWED.has(url.pathname.slice(1))) return null
    url.searchParams.delete('from')
    return `${url.pathname}${url.search}`
  } catch { return null }
}

export function withReturn(to: string, from: string): string {
  const url = new URL(to, 'https://control-tower.invalid')
  const safe = safeReturnPath(from)
  if (safe) url.searchParams.set('from', safe)
  return `${url.pathname}${url.search}${url.hash}`
}
