import { describe, expect, it } from 'vitest'
import { mensajeDeError } from './api'
import { interfieren, miCanal, slotDe } from './canales'
import { diasHasta, relativa, soloFecha, soloHora } from './fechas'
import { buildSlotViews } from './fpv'
import type { CanalEstado, CanalUsuario } from './types'

const u = (usuario_id: number, en_vuelo = false, sub_canal: string | null = null): CanalUsuario => ({ usuario_id, nombre: `P${usuario_id}`, en_vuelo, es_invitado: false, sub_canal })
const c = (canal_numero: number, ...usuarios: CanalUsuario[]): CanalEstado => ({ canal_numero, usuarios, en_vuelo: usuarios.some(x => x.en_vuelo), piloto_volando: null })
const yo = (x: CanalUsuario) => x.usuario_id === 1

describe('canales', () => {
  it('avisa cuando otro piloto vuela en mi canal', () => {
    expect(miCanal([c(1, u(1), u(2, true))], yo)?.otro?.usuario_id).toBe(2)
    expect(miCanal([c(1, u(1), u(2))], yo)?.otro).toBeNull()
    expect(miCanal([c(1, u(1)), c(2, u(2, true))], yo)?.otro).toBeNull()
    expect(miCanal([c(1, u(2, true))], yo)).toBeNull()
  })
  it('solo separa subfrecuencias distintas y conocidas', () => {
    expect(interfieren('O4-5', 'O4-6')).toBe(false)
    expect(interfieren('O4-5', 'O4-5')).toBe(true)
    expect(interfieren(null, 'O4-5')).toBe(true)
  })
  it('encuentra mi canal en todos los sistemas', () => {
    const panel = [1, 2, 3, 4, 5, 6, 7, 8].map(n => (n === 1 ? c(1, u(1)) : c(n)))
    for (const s of ['raceband', 'dji', 'o3', 'o4', 'walksnail'] as const) expect(slotDe(buildSlotViews(panel, s), miCanal(panel, yo))?.canalNumero).toBe(1)
  })
})
describe('fechas', () => {
  const hoy = new Date(2026, 11, 27, 23, 30)
  it('cuenta días naturales, no bloques de 24 horas', () => {
    expect(diasHasta('2026-12-28T00:15:00', hoy)).toBe(1)
    expect(relativa('2026-12-26T09:00:00', hoy)).toBe('ayer')
    expect(relativa('2026-12-27T01:00:00', hoy)).toBe('hoy')
  })
  it('no mueve la hora al editar', () => { expect(soloFecha('2027-01-03T00:30:00') + soloHora('2027-01-03T00:30:00')).toBe('2027-01-0300:30') })
})
it('traduce los errores de validación', () => {
  expect(mensajeDeError({ detail: [{ loc: ['body', 'titulo'], msg: 'muy corto' }] }, 422)).toBe('Título: muy corto')
  expect(mensajeDeError({ detail: 'No' }, 400)).toBe('No')
})
