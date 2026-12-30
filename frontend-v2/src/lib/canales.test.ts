import { describe, expect, it } from 'vitest'
import { avisoDeVuelo, deVecinos, interferencia, libres, miCanal, Posicion, slotDe, textoImpide, textoInterferencia } from './canales'
import { buildSlotViews, FPV_SYSTEMS, FREQ_MHZ, gafasGuardadas, getDisplaySlots, tecnologiaDe } from './fpv'
import type { CanalEstado, CanalUsuario, Tecnologia } from './types'

const A = 'analogico', D = 'digital'
type T = Tecnologia | null
const u = (nombre: string, tecnologia: T = null, en_vuelo = false, sub_canal: string | null = null): CanalUsuario => ({ usuario_id: 0, nombre, en_vuelo, es_invitado: false, sub_canal, tecnologia })
const panel = (en: Record<number, CanalUsuario[]>): CanalEstado[] => [1, 2, 3, 4, 5, 6, 7, 8].map(n => ({ canal_numero: n, usuarios: en[n] ?? [], en_vuelo: false, piloto_volando: null }))
const yo = (x: CanalUsuario) => x.nombre === 'Yo'
/** Canales que un piloto ve con interferencias de los vecinos. */
const marcados = (p: CanalEstado[], tecnologia: T, segura = true) =>
  p.map(c => c.canal_numero).filter(canal => deVecinos(p, { canal, subCanal: null, tecnologia }, yo).some(i => i.segura === segura))

describe('la regla', () => {
  // La misma tabla que backend/tests/test_canales.py
  const casos: [[number, string | null, T], [number, string | null, T], ReturnType<typeof interferencia>][] = [
    [[4, null, A], [4, null, A], 'segura'], [[4, null, D], [4, null, D], 'segura'],
    [[4, null, A], [4, null, D], 'segura'], [[4, null, null], [4, null, D], 'segura'],
    [[5, 'O4-5', D], [5, 'O4-6', D], null], [[5, 'O4-5', D], [5, 'O4-5', D], 'segura'], [[5, 'O4-5', D], [5, null, A], 'segura'],
    [[4, null, D], [3, null, A], 'segura'], [[4, null, D], [5, null, A], 'segura'],
    [[1, null, D], [2, null, A], 'segura'], [[8, null, D], [7, null, A], 'segura'],
    [[5, 'O4-5', D], [4, null, A], 'segura'], [[5, 'O4-6', D], [4, null, A], 'segura'],
    [[5, 'O4-5', D], [6, null, A], 'segura'], [[5, 'O4-6', D], [6, null, A], 'segura'],
    [[4, null, D], [5, null, D], null], [[4, null, A], [5, null, A], null],
    [[4, null, null], [5, null, A], 'posible'], [[4, null, null], [5, null, D], 'posible'], [[4, null, null], [5, null, null], 'posible'],
    [[4, null, D], [2, null, A], null], [[4, null, D], [6, null, A], null], [[4, null, null], [6, null, A], null], [[1, null, D], [8, null, A], null],
  ]
  it.each(casos)('%j con %j: %s, en los dos sentidos (CNL-7, CNL-16, CNL-17, CNL-24, CNL-28)', (x, y, esperado) => {
    const [a, b] = [x, y].map(([canal, subCanal, tecnologia]): Posicion => ({ canal, subCanal, tecnologia }))
    expect(interferencia(a, b)).toBe(esperado)
    expect(interferencia(b, a)).toBe(esperado)
  })
})

describe('qué canales se marcan', () => {
  it('los dos vecinos, y solo a la otra tecnología (CNL-16 a CNL-19)', () => {
    expect(marcados(panel({ 4: [u('Ana', D)] }), A)).toEqual([3, 5])
    expect(marcados(panel({ 4: [u('Ana', D)] }), D)).toEqual([])
    expect(marcados(panel({ 4: [u('Luis', A)] }), D)).toEqual([3, 5])
    expect(marcados(panel({ 4: [u('Luis', A)] }), A)).toEqual([])
  })
  it('en los extremos solo hay uno', () => {
    expect(marcados(panel({ 1: [u('Ana', D)] }), A)).toEqual([2])
    expect(marcados(panel({ 8: [u('Ana', D)] }), A)).toEqual([7])
  })
  it('sin conocer la tecnología son posibles, para todos (CNL-28)', () => {
    const p = panel({ 4: [u('Ana')] })
    for (const t of [A, D, null] as T[]) { expect(marcados(p, t)).toEqual([]); expect(marcados(p, t, false)).toEqual([3, 5]) }
  })
  it('uno mismo no se marca nada', () => {
    const p = panel({ 4: [u('Yo')] })
    expect(marcados(p, null, false)).toEqual([])
    expect(miCanal(p, yo)?.vecinos).toEqual([])
  })
  it('se nombra a todos los que estorban, con el canal de las gafas de quien mira (CNL-18, CNL-25)', () => {
    const p = panel({ 4: [u('Ana', D)], 6: [u('Eva', D), u('Leo')] })
    const v = deVecinos(p, { canal: 5, subCanal: null, tecnologia: A }, yo)
    expect(v.map(i => textoInterferencia(i, 'analogico'))).toEqual(['Interferencias con Ana (canal R4)', 'Interferencias con Eva (canal R6)', 'Posibles interferencias con Leo (canal R6)'])
    expect(textoInterferencia(v[1], 'dji')).toBe('Interferencias con Eva (canal CH8)')
    expect(textoInterferencia(v[1], 'o4')).toBe('Interferencias con Eva (canal 6)')
  })
  it('O4-5 se nombra así solo a quien lleva DJI O4', () => {
    const [i] = deVecinos(panel({ 5: [u('Ana', D, false, 'O4-5')] }), { canal: 4, subCanal: null, tecnologia: A }, yo)
    expect(textoInterferencia(i, 'o4')).toContain('canal O4-5')
    expect(textoInterferencia(i, 'analogico')).toContain('canal R5')
  })
  it('no cuentan como libres, salvo que solo sea posible (CNL-27)', () => {
    const cuenta = (p: CanalEstado[], t: T) => libres(buildSlotViews(p, 'analogico'), p, t, yo)
    expect(cuenta(panel({}), A)).toBe(8)
    expect(cuenta(panel({ 4: [u('Ana', D)] }), A)).toBe(5)
    expect(cuenta(panel({ 4: [u('Ana', D)] }), D)).toBe(7)
    expect(cuenta(panel({ 4: [u('Ana')] }), A)).toBe(7)
  })
})

describe('mi canal', () => {
  it('impide despegar quien vuela e interfiere, en el mismo canal o al lado (CNL-6, CNL-20)', () => {
    const impide = (p: CanalEstado[]) => miCanal(p, yo)?.impiden.map(i => i.nombre)
    expect(impide(panel({ 1: [u('Yo', A), u('Ana', A, true)] }))).toEqual(['Ana'])
    expect(impide(panel({ 1: [u('Yo', A), u('Ana', A)] }))).toEqual([])
    expect(impide(panel({ 4: [u('Yo', A)], 5: [u('Ana', D, true)] }))).toEqual(['Ana'])
    expect(impide(panel({ 4: [u('Yo', A)], 5: [u('Ana', A, true)] }))).toEqual([])
    expect(impide(panel({ 4: [u('Yo', A)], 5: [u('Ana', null, true)] }))).toEqual([])
    expect(impide(panel({ 3: [u('Ana', D, true)], 4: [u('Yo', A), u('Eva', D, true)] }))).toEqual(['Eva', 'Ana'])
    expect(impide(panel({ 1: [u('Ana', D, true)] }))).toBeUndefined()
  })
  it('en tierra, el vecino se avisa sin impedir (CNL-21)', () => {
    const m = miCanal(panel({ 4: [u('Yo', A)], 5: [u('Ana', D)] }), yo)
    expect(m?.impiden).toEqual([])
    expect(m?.vecinos).toMatchObject([{ nombre: 'Ana', canal: 5, segura: true, volando: false }])
  })
  it('dice quién y dónde', () => {
    const m = miCanal(panel({ 3: [u('Ana', D, true)], 4: [u('Yo', A), u('Eva', D, true)] }), yo)!
    expect(m.impiden.map(i => textoImpide(i, m, 'analogico'))).toEqual(['Eva está volando aquí.', 'Ana está volando en el canal R3 y te interfiere.'])
  })
  it('el aviso de Inicio cubre también a los vecinos (CNL-27)', () => {
    const aviso = (p: CanalEstado[]) => avisoDeVuelo(miCanal(p, yo)!, 'analogico')
    expect(aviso(panel({ 4: [u('Yo', A)], 5: [u('Ana', D)] }))).toBeNull()
    expect(aviso(panel({ 4: [u('Yo', A), u('Ana', D, true)] }))).toEqual({ titulo: 'No vueles: Ana está en el aire', detalle: 'Comparte contigo el canal R4' })
    expect(aviso(panel({ 4: [u('Yo', A, true)], 5: [u('Ana', D, true)] }))).toEqual({ titulo: 'Aterriza: Ana está en el aire', detalle: 'Te interfiere desde el canal R5' })
    expect(aviso(panel({ 3: [u('Eva', D, true)], 4: [u('Yo', A)], 5: [u('Ana', D, true)] }))).toEqual({ titulo: 'No vueles: Eva y Ana están en el aire', detalle: 'Eva, canal R3. Ana, canal R5' })
  })
  it('se encuentra en todos los sistemas (CNL-8)', () => {
    const p = panel({ 1: [u('Yo')] })
    for (const s of FPV_SYSTEMS) expect(slotDe(buildSlotViews(p, s.id), miCanal(p, yo))?.canalNumero).toBe(1)
  })
})

describe('gafas', () => {
  it('la opción mezclada son ahora tres, con los mismos canales (CNL-11)', () => {
    expect(FPV_SYSTEMS.slice(0, 3).map(s => [s.label, s.tecnologia])).toEqual([['Analógico', A], ['DJI O4 (Race)', D], ['HDZero', D]])
    for (const s of ['analogico', 'o4race', 'hdzero'] as const) {
      expect(getDisplaySlots(s).map(x => x.label)).toEqual(['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'R8'])
      expect(FREQ_MHZ[s][0]).toBe('5658')
    }
    expect(FPV_SYSTEMS.filter(s => tecnologiaDe(s.id) === A).map(s => s.id)).toEqual([A])
  })
  it('quien tenía la mezclada, o ninguna, vuelve a elegir (CNL-12)', () => {
    expect(gafasGuardadas(null, 'raceband')).toBeNull()
    expect(gafasGuardadas(null, null)).toBeNull()
    expect(gafasGuardadas('toString', 'constructor')).toBeNull()
  })
  it('se aprovecha lo elegido antes, y manda lo nuevo', () => {
    expect(gafasGuardadas(null, 'dji')).toBe('dji')
    expect(gafasGuardadas('hdzero', 'dji')).toBe('hdzero')
  })
})
