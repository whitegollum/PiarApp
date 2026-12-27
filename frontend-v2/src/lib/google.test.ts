import { afterEach, expect, it, vi } from 'vitest'
import { buildGoogleOAuthUrl, getStoredGoogleRedirect, getStoredGoogleState } from './google'

const VUELTA = 'https://app2.cerdosvoladores.org/auth/google/callback'

function web() {
  const m = new Map<string, string>()
  vi.stubGlobal('sessionStorage', { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => m.set(k, v) })
  vi.stubGlobal('window', { crypto, location: { origin: 'https://app2.cerdosvoladores.org' } })
}
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs() })

it('sale hacia Google y vuelve al mismo dominio', () => {
  web(); vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cliente')
  const q = new URL(buildGoogleOAuthUrl()).searchParams
  expect(q.get('client_id')).toBe('cliente')
  expect(q.get('redirect_uri')).toBe(VUELTA)
  expect(getStoredGoogleRedirect()).toBe(VUELTA)
  expect(q.get('state')).toBe(getStoredGoogleState())
})
it('avisa si el servidor no tiene Google configurado', () => {
  web(); vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '')
  expect(buildGoogleOAuthUrl).toThrow('no está configurado')
})
