import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom/server'
import { describe, expect, it } from 'vitest'
import { ApiError } from '../lib/api'
import { MiniWebcam, TarjetaWebcams, useWebcams } from './Webcam'

const ahora = new Date('2026-12-30T16:53:00Z')
const hace = (min: number) => new Date(ahora.getTime() - min * 60e3)
const c = { numero: 2, nombre: 'Cielo', ultima_imagen_en: '2026-12-30T16:52:07Z' }
const w = { error: null, ahora, zona: 'Europe/Madrid' }
const foto = (min: number) => ({ url: 'blob:x', fecha: hace(min), marca: 1, cargando: false })
const sinRed = { texto: 'No hay conexión con el servidor.', status: 0 }
const pinta = (e: JSX.Element) => renderToStaticMarkup(<StaticRouter location="/">{e}</StaticRouter>)
const mini = (p: Partial<Parameters<typeof MiniWebcam>[0]>) => pinta(<MiniWebcam c={c} w={w} to="/clubes/1/webcams?camara=2" {...p} />)

describe('una webcam en Inicio', () => {
  it('enseña la foto, el nombre y la hora, y lleva a su cámara (VIS-1, VIS-3, VIS-10)', () => {
    const h = mini({ a: foto(3) })
    expect(h).toContain('href="/clubes/1/webcams?camara=2"')
    expect(h).toContain('src="blob:x"')
    expect(h).toContain('Cielo')
    expect(h).toContain('Hace 3 minutos · 17:50')
    expect(h).not.toContain('class="aviso')
  })
  it('avisa con icono y texto si la foto es antigua, y la sigue enseñando (VIS-11)', () => {
    const h = mini({ a: foto(11) })
    expect(h).toContain('Sin fotos nuevas desde las 17:42.')
    expect(h).toMatch(/class="aviso[^>]*><svg/)
    expect(h).toContain('src="blob:x"')
  })
  it('sin conexión no culpa a la cámara, y conserva la foto con su hora (VIS-12, VIS-23)', () => {
    const h = mini({ a: foto(11), w: { ...w, error: sinRed } })
    expect(h).not.toContain('Sin fotos nuevas')
    expect(h).toContain('Hace 11 minutos · 17:42')
    expect(h).toContain('src="blob:x"')
  })
  it('dice si no ha enviado nunca, y no parece que esté cargando', () => {
    const h = mini({ c: { ...c, ultima_imagen_en: null } })
    expect(h).toContain('Esta cámara todavía no ha enviado ninguna imagen')
    expect(h).not.toContain('hueso')
    expect(mini({})).toContain('hueso')
  })
  it('un fallo al descargar se dice en esa cámara (VIS-24)', () => {
    const h = mini({ a: { marca: 0, cargando: false, error: new ApiError('El servidor ha tenido un problema.', 500) } })
    expect(h).toContain('El servidor ha tenido un problema.')
    expect(h).not.toContain('hueso')
  })
})

describe('la tarjeta de webcams en Inicio', () => {
  type W = ReturnType<typeof useWebcams>
  const tarjeta = (p: Partial<W>) => pinta(<TarjetaWebcams ruta="/clubes/1" base="/clubes/1" w={{ ...w, datos: null, cargando: false, recargar: async () => {}, ...p }} />)
  const datos = { ahora: ahora.toISOString(), zona_horaria: 'Europe/Madrid', camaras: [{ ...c, numero: 1, nombre: 'Pista' }, c] }

  it('sin webcams, cargando o si falla la consulta, no aparece (VIS-2, VIS-4)', () => {
    expect(tarjeta({ datos: { ...datos, camaras: [] } })).toBe('')
    expect(tarjeta({ cargando: true })).toBe('')
    expect(tarjeta({ error: sinRed })).toBe('')
  })
  it('enseña todas, cada una con su enlace (VIS-1, VIS-3)', () => {
    const h = tarjeta({ datos })
    expect([...h.matchAll(/href="([^"]+)"/g)].map(x => x[1])).toEqual(['/clubes/1/webcams?camara=1', '/clubes/1/webcams?camara=2'])
    expect(h).not.toContain('Reintentar')
  })
  it('un fallo de la consulta se dice una sola vez, con botón para reintentar', () => {
    const h = tarjeta({ datos, error: sinRed })
    expect(h.match(/Sin conexión/g)).toHaveLength(1)
    expect(h).toContain('Reintentar')
  })
})
