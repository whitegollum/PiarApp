import { describe, expect, it } from 'vitest'
import { mensajeDeError } from './api'
import { diasHasta, relativa, soloFecha, soloHora } from './fechas'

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
