import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './api'
import { avisoDeFoto, desfase, diaYHora, haceCuanto, horaDeFoto, LIMITE, periodo } from './webcams'

const zona = 'Europe/Madrid'
const f = (s: string) => new Date(s)
const ahora = f('2026-12-30T16:53:00Z')

describe('hora de las webcams', () => {
  it('va en la hora del club, y con el día si no es de hoy (VIS-10)', () => {
    expect(horaDeFoto(f('2026-12-30T15:52:07Z'), zona, ahora)).toBe('16:52')
    expect(horaDeFoto(f('2026-12-30T15:52:07Z'), 'Atlantic/Canary', ahora)).toBe('15:52')
    expect(horaDeFoto(f('2026-12-29T15:52:07Z'), zona, ahora)).toBe('29 dic, 16:52')
    expect(horaDeFoto(f('2025-12-30T15:52:07Z'), zona, ahora)).toBe('30 dic 2025, 16:52')
  })
  it('cambia de día a medianoche del club, no en UTC ni en el móvil', () => {
    const noche = f('2026-12-30T23:10:00Z') // 00:10 del 31 en Madrid
    expect(horaDeFoto(f('2026-12-30T23:05:00Z'), zona, noche)).toBe('00:05')
    expect(horaDeFoto(f('2026-12-30T22:55:00Z'), zona, noche)).toBe('30 dic, 23:55')
  })
  it('respeta el cambio de hora', () => {
    expect(diaYHora(f('2026-10-25T00:30:00Z'), zona, ahora)).toBe('25 oct, 02:30')
    expect(diaYHora(f('2026-10-25T01:30:00Z'), zona, ahora)).toBe('25 oct, 02:30')
    expect(diaYHora(f('2026-10-25T02:30:00Z'), zona, ahora)).toBe('25 oct, 03:30')
  })
  it('dice cuánto hace (VIS-12)', () => {
    expect([-5e3, 59e3, 60e3, 119e3, 120e3, 3599e3, 3600e3, 7200e3, 86400e3, 3 * 86400e3].map(haceCuanto)).toEqual([
      'Ahora mismo', 'Ahora mismo', 'Hace 1 minuto', 'Hace 1 minuto', 'Hace 2 minutos', 'Hace 59 minutos', 'Hace 1 hora', 'Hace 2 horas', 'Hace 1 día', 'Hace 3 días'])
  })
  it('las animaciones dicen su periodo (VIS-13)', () => {
    expect(periodo('dia', f('2026-12-30T15:52:07Z'), zona, ahora)).toBe('Últimas 24 horas, hasta el 30 dic, 16:52')
  })
})

describe('avisos de las webcams', () => {
  const hace = (ms: number) => new Date(ahora.getTime() - ms)
  it('avisa pasados 10 minutos, no antes (VIS-11)', () => {
    expect(avisoDeFoto({ fecha: hace(LIMITE), ahora, zona })).toBeNull()
    expect(avisoDeFoto({ fecha: hace(LIMITE + 1000), ahora, zona })).toEqual({ texto: 'Sin fotos nuevas desde las 17:42.', reintentar: false })
    expect(avisoDeFoto({ fecha: hace(864e5), ahora, zona })?.texto).toBe('Sin fotos nuevas desde el 29 dic, 17:53.')
  })
  it('con el reloj del móvil mal, cuenta con el del servidor (VIS-11, VIS-12)', () => {
    for (const mal of [-3600e3, 3600e3]) {
      const movil = ahora.getTime() + mal
      // Un minuto después de la consulta, según el móvil
      const corregida = new Date(movil + 60e3 + desfase(ahora.toISOString(), movil))
      expect(haceCuanto(corregida.getTime() - hace(60e3).getTime())).toBe('Hace 2 minutos')
      expect(avisoDeFoto({ fecha: hace(60e3), ahora: corregida, zona })).toBeNull()
    }
  })
  it('sin conexión no culpa a la cámara (VIS-23)', () => {
    const fallo = { texto: 'No hay conexión con el servidor.', status: 0 }
    expect(avisoDeFoto({ fallo, fecha: hace(LIMITE * 5), ahora, zona })).toEqual({ texto: 'Sin conexión: puede haber fotos más nuevas.', reintentar: true })
    expect(avisoDeFoto({ fallo, ahora, zona })?.texto).toBe('Sin conexión con el servidor.')
  })
  it('un error del servidor se cuenta y se puede reintentar (VIS-23)', () => {
    expect(avisoDeFoto({ fallo: { texto: 'El servidor ha tenido un problema.', status: 500 }, fecha: hace(0), ahora, zona })).toEqual({ texto: 'El servidor ha tenido un problema.', reintentar: true })
  })
  it('sin fotos todavía no hay nada que avisar', () => expect(avisoDeFoto({ ahora, zona })).toBeNull())
})

describe('api.archivo', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })
  const servidor = (cuerpo: (s: AbortSignal) => BodyInit | ReadableStream, status = 200) => {
    vi.stubGlobal('localStorage', { getItem: () => null })
    vi.stubGlobal('fetch', async (_: string, o: RequestInit) => new Response(cuerpo(o.signal!), { status, headers: { 'Last-Modified': 'Wed, 30 Dec 2026 15:52:07 GMT', 'Content-Type': 'video/mp4' } }))
  }
  /** Manda algo y se queda parado, como con mala cobertura. */
  const atascado = (s: AbortSignal) => new ReadableStream({ start(c) { c.enqueue(new Uint8Array(3)); s.addEventListener('abort', () => c.error(s.reason)) } })
  const error = (p: Promise<unknown>) => p.then(() => { throw new Error('No ha fallado') }, e => e as ApiError)

  it('da el archivo con su hora', async () => {
    servidor(() => 'video')
    const a = await api.archivo('/x')
    expect([a.blob.size, a.blob.type, a.fecha.toISOString()]).toEqual([5, 'video/mp4', '2026-12-30T15:52:07.000Z'])
  })
  it('si se agota el tiempo a media descarga, lo explica (WEB-4)', async () => {
    servidor(atascado)
    const e = await error(api.archivo('/x', { espera: 30 }))
    expect(e).toBeInstanceOf(ApiError)
    expect([e.status, e.message]).toEqual([0, 'La descarga ha tardado demasiado. Inténtalo con mejor cobertura.'])
  })
  it('se puede cancelar', async () => {
    servidor(atascado)
    const c = new AbortController()
    const e = error(api.archivo('/x', { senal: c.signal }))
    c.abort()
    expect((await e).message).toBe('Se ha cortado la descarga.')
  })
  it('conserva el mensaje del servidor', async () => {
    servidor(() => '{"detail":"Todavía no hay imágenes para esta animación"}', 404)
    const e = await error(api.archivo('/x'))
    expect([e.status, e.message]).toEqual([404, 'Todavía no hay imágenes para esta animación'])
  })
})
