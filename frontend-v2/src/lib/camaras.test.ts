import { describe, expect, it } from 'vitest'
import { alCambiar, comandos, fotos, peso, ultimaFoto, ultimoIntento } from './camaras'
import type { CamaraConfig, Origen } from './types'

// La imagen de Docker pasa estas pruebas sin la carpeta docs. Con ella, la guía tiene que estar
const docs = import.meta.glob<string>('../../../docs/*.md', { query: '?raw', import: 'default' })
const zona = 'Europe/Madrid'
const ahora = new Date('2026-12-30T17:05:00Z')
const c = (d: Partial<CamaraConfig> = {}): CamaraConfig => ({
  numero: 1, nombre: 'Pista', origen: 'http', ultima_imagen_en: '2026-12-30T17:04:00Z', tiene_url: true, servidor: 'camara.example',
  recogida_intento_en: '2026-12-30T17:04:00Z', recogida_error: null, ftp: { servidor: null, puerto: 21, usuario: 'camara1', carpeta: '/1' }, ...d,
})

describe('configuración de las cámaras', () => {
  it('dice cuándo llegó la última foto y avisa a los 10 minutos, en la hora del club (ORI-10)', () => {
    expect(ultimaFoto(c(), ahora, zona)).toEqual({ aviso: false, texto: 'Última foto: hace 1 minuto · 18:04' })
    expect(ultimaFoto(c({ ultima_imagen_en: '2026-12-30T16:55:00Z' }), ahora, zona).aviso).toBe(false)
    expect(ultimaFoto(c({ ultima_imagen_en: '2026-12-30T16:54:59Z' }), ahora, zona)).toEqual({ aviso: true, texto: 'Sin fotos nuevas desde las 17:54.' })
    expect(ultimaFoto(c({ ultima_imagen_en: null }), ahora, zona)).toEqual({ aviso: false, texto: 'Todavía no ha llegado ninguna foto.' })
  })
  it('de una desactivada no avisa: es normal que no lleguen', () => {
    expect(ultimaFoto(c({ origen: 'desactivada', ultima_imagen_en: '2026-12-29T17:05:00Z' }), ahora, zona)).toEqual({ aviso: false, texto: 'Última foto: hace 1 día · 29 dic, 18:05' })
  })
  it('cuenta el último intento, también si falló, y solo con HTTP (CAM-41)', () => {
    expect(ultimoIntento(c(), ahora, zona)).toEqual({ ok: true, texto: 'La cámara responde. Último intento, 18:04.' })
    expect(ultimoIntento(c({ recogida_error: 'La cámara no responde a tiempo' }), ahora, zona)).toEqual({ ok: false, texto: 'Último intento, 18:04: La cámara no responde a tiempo. Se repite cada minuto.' })
    expect(ultimoIntento(c({ recogida_intento_en: null }), ahora, zona)?.ok).toBe(true)
    expect(ultimoIntento(c({ origen: 'ftp' }), ahora, zona)).toBeNull()
  })
  it('al confirmar dice siempre que las fotos se conservan, y al dejar el FTP, que se apague el envío (ORI-9)', () => {
    const todos: Origen[] = ['desactivada', 'ftp', 'http']
    for (const de of todos) for (const a of todos.filter(o => o !== de)) {
      const t = alCambiar(de, a)
      expect(t).toMatch(/ya hay se conservan/)
      expect(/Apaga también el envío/.test(t)).toBe(de === 'ftp')
      expect(/fotos de las dos/.test(t)).toBe(a !== 'desactivada')
    }
    expect(alCambiar('ftp', 'desactivada')).toMatch(/^Los socios dejarán de verla/)
    expect(alCambiar('ftp', 'http')).toMatch(/no se guardará lo que envíe por FTP/)
    expect(alCambiar('desactivada', 'ftp')).toMatch(/volverán a verla/)
  })
  it.skipIf(!Object.keys(docs).length)('los comandos son los de la guía de despliegue (ORI-17)', async () => {
    const guia = await docs['../../../docs/DEPLOYMENT.md']()
    // Línea o código entero: un trozo de otro comando no vale
    const enGuia = new Set([...guia.matchAll(/`([^`\n]+)`/g)].map(m => m[1]).concat(guia.split(/\r?\n/).map(l => l.trim())))
    for (const { orden } of comandos(1)) expect(enGuia).toContain(orden)
  })
  it('los comandos llevan el número de la cámara (ORI-17)', () => {
    expect(comandos(2).map(x => x.orden)).toEqual(comandos(1).map(x => x.orden.replace('alta 1', 'alta 2')))
    expect(() => comandos(3)).toThrow()
  })
  it('da tamaños y cantidades', () => {
    expect([peso(300), peso(312_400), peso(1_250_000)]).toEqual(['1 KB', '312 KB', '1,3 MB'])
    expect([fotos(1), fotos(214)]).toEqual(['1 foto', '214 fotos'])
  })
})
