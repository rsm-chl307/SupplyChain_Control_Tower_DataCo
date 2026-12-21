import { describe, expect, it } from 'vitest'
import { safeReturnPath, withReturn } from './contextLinks'

describe('analytical return links', () => {
  it('keeps relevant in-app context and rejects external or unknown destinations', () => {
    const destination = withReturn('/investigation?scenario=Baseline&product=1001', '/risks?scenario=Baseline&product=1001')
    const query = new URL(destination, 'https://control-tower.invalid').searchParams
    expect(query.get('scenario')).toBe('Baseline')
    expect(query.get('product')).toBe('1001')
    expect(query.get('from')).toBe('/risks?scenario=Baseline&product=1001')
    expect(safeReturnPath('//evil.example/risks')).toBeNull()
    expect(safeReturnPath('https://evil.example/risks')).toBeNull()
    expect(safeReturnPath('/unknown')).toBeNull()
  })
})
