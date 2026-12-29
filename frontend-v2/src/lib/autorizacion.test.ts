import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { destinoAlCancelar, guardarPendiente, leerPeticion, olvidarPendiente, trasEntrar } from './autorizacion'

const VUELTA = 'https://robots.cerdosvoladores.org/api/auth/vuelta'
const BUENA = { response_type: 'code', client_id: 'robots', redirect_uri: VUELTA, state: 'a b&c=ñ+', code_challenge: 'reto', code_challenge_method: 'S256' }
const busqueda = (cambios: Record<string, string> = {}) => `?${new URLSearchParams({ ...BUENA, ...cambios })}`

beforeEach(() => {
  const m = new Map<string, string>()
  vi.stubGlobal('sessionStorage', { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => m.set(k, v), removeItem: (k: string) => m.delete(k) })
})
afterEach(() => { vi.unstubAllGlobals() })

it('lee la petición sin alterar el state', () => {
  const { response_type: _, ...esperada } = BUENA
  expect(leerPeticion(busqueda())).toEqual(esperada)
})
it('rechaza una petición incompleta o de otro tipo', () => {
  for (const k of Object.keys(BUENA)) expect(leerPeticion(busqueda({ [k]: '' })), k).toBeNull()
  expect(leerPeticion(busqueda({ response_type: 'token' }))).toBeNull()
  expect(leerPeticion(busqueda({ code_challenge_method: 'plain' }))).toBeNull()
  expect(leerPeticion('')).toBeNull()
})
it('al cancelar vuelve con el error y el mismo state', () => {
  const u = new URL(destinoAlCancelar(leerPeticion(busqueda())!))
  expect(u.origin + u.pathname).toBe(VUELTA)
  expect(Object.fromEntries(u.searchParams)).toEqual({ error: 'access_denied', state: BUENA.state })
})
it('tras entrar se vuelve a la autorización pendiente, y si no, al inicio', () => {
  expect(trasEntrar()).toBe('/')
  guardarPendiente(busqueda())
  expect(trasEntrar()).toBe(`/autorizar${busqueda()}`)
  olvidarPendiente()
  expect(trasEntrar()).toBe('/')
})
