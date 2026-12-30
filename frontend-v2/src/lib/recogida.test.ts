import { describe, expect, it } from 'vitest'
import { peso, ultimoIntento } from './recogida'
import type { CamaraRecogida } from './types'

const ahora = new Date(2026, 11, 30, 18, 5)
const c = (d: Partial<CamaraRecogida> = {}): CamaraRecogida => ({ numero: 1, nombre: 'Pista', tiene_url: true, servidor: 'camara.example', recogida_activa: true, recogida_intento_en: new Date(2026, 11, 30, 18, 4).toISOString(), recogida_error: null, ...d })

describe('recogida de imágenes', () => {
  it('cuenta el último intento, también si falló (CAM-41)', () => {
    expect(ultimoIntento(c(), ahora)).toEqual({ ok: true, texto: 'Última imagen recogida hoy a las 18:04.' })
    expect(ultimoIntento(c({ recogida_error: 'La cámara no responde a tiempo' }), ahora)).toEqual({ ok: false, texto: 'Último intento, hoy a las 18:04: La cámara no responde a tiempo. Se repite cada minuto.' })
  })
  it('no enseña un resultado antiguo si está parada, ni falla si aún no hay intentos', () => {
    expect(ultimoIntento(c({ recogida_activa: false }), ahora)).toBeNull()
    expect(ultimoIntento(c({ recogida_intento_en: null }), ahora)?.ok).toBe(true)
  })
  it('da el tamaño de la imagen', () => {
    expect([peso(300), peso(312_400), peso(1_250_000)]).toEqual(['1 KB', '312 KB', '1,3 MB'])
  })
})
