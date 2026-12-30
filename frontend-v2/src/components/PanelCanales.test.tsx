import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { miCanal } from '../lib/canales'
import type { CanalUsuario, Tecnologia } from '../lib/types'
import { PanelCanales } from './PanelCanales'

const u = (nombre: string, tecnologia: Tecnologia | null, en_vuelo = false): CanalUsuario => ({ usuario_id: 0, nombre, en_vuelo, es_invitado: false, sub_canal: null, tecnologia })
const nada = async () => {}
const esYo = (x: CanalUsuario) => x.nombre === 'Yo'

function pinta(en: Record<number, CanalUsuario[]>, guardado: Record<string, string>) {
  vi.stubGlobal('localStorage', { getItem: (k: string) => guardado[k] ?? null })
  const panel = { canales: [1, 2, 3, 4, 5, 6, 7, 8].map(n => ({ canal_numero: n, usuarios: en[n] ?? [], en_vuelo: false, piloto_volando: null })) }
  const html = renderToStaticMarkup(<PanelCanales panel={panel} sinSenal={false} mio={miCanal(panel.canales, esYo)} esYo={esYo} retrato={null} entrar={nada} dejar={nada} volar={nada} cambiarTecnologia={async () => true} refrescar={nada} />)
  const boton = (t: string) => html.match(/<button.*?<\/button>/g)?.find(b => b.endsWith(`>${t}</button>`))
  return { html, tarjetas: html.split('class="item"').slice(1), apagado: (t: string) => { const b = boton(t); expect(b, t).toBeTruthy(); return b!.includes('disabled=""') } }
}
afterEach(() => { vi.unstubAllGlobals() })

describe('panel de canales', () => {
  it('sin elegir gafas se ven los canales, pero no se entra (CNL-12)', () => {
    for (const guardado of [{}, { piar_fpv_system: 'raceband' }] as Record<string, string>[]) {
      const p = pinta({}, guardado)
      expect(p.html).toContain('Elige tus gafas')
      expect(p.tarjetas[0]).toContain('R1')
      expect(p.apagado('Entrar')).toBe(true)
    }
    const p = pinta({}, { piar_gafas: 'hdzero' })
    expect(p.html).not.toContain('Elige tus gafas')
    expect(p.apagado('Entrar')).toBe(false)
  })
  it('quien ya estaba dentro despega y sale aunque no haya elegido', () => {
    const p = pinta({ 4: [u('Yo', null)] }, {})
    expect(p.apagado('A volar')).toBe(false)
    expect(p.apagado('Salir')).toBe(false)
  })
  it('un canal con interferencias se ve ocupado, con quién y dónde, y se puede entrar (CNL-15, CNL-18, CNL-20)', () => {
    const { tarjetas } = pinta({ 4: [u('Ana', 'digital', true)] }, { piar_gafas: 'analogico' })
    expect(tarjetas[3]).toContain('Ana, digital')
    for (const i of [2, 4]) {
      expect(tarjetas[i]).toContain('Ocupado')
      expect(tarjetas[i]).toContain('Interferencias con Ana (canal R4)')
      expect(tarjetas[i]).toContain('<svg')
      expect(tarjetas[i]).not.toContain('disabled=""')
    }
    expect(tarjetas[1]).toContain('Libre')
    expect(tarjetas[5]).toContain('Libre')
  })
  it('una interferencia posible no se da por ocupada (CNL-28)', () => {
    const { tarjetas } = pinta({ 4: [u('Ana', null)] }, { piar_gafas: 'analogico' })
    expect(tarjetas[2]).toContain('Posibles interferencias con Ana')
    expect(tarjetas[2]).not.toContain('Ocupado')
  })
  it('no deja despegar con un vecino que interfiere en el aire, pero sí aterrizar (CNL-20)', () => {
    const p = pinta({ 4: [u('Yo', 'analogico')], 5: [u('Ana', 'digital', true)] }, { piar_gafas: 'analogico' })
    expect(p.html).toContain('Ana está volando en el canal R5 y te interfiere. No despegues.')
    expect(p.apagado('A volar')).toBe(true)
    expect(pinta({ 4: [u('Yo', 'analogico', true)], 5: [u('Ana', 'digital', true)] }, { piar_gafas: 'analogico' }).apagado('Aterrizar')).toBe(false)
  })
  it('con el vecino en tierra avisa y deja despegar (CNL-21)', () => {
    const p = pinta({ 4: [u('Yo', 'analogico')], 5: [u('Ana', 'digital')] }, { piar_gafas: 'analogico' })
    expect(p.html.split('class="item"')[0]).toContain('Interferencias con Ana (canal R5)')
    expect(p.apagado('A volar')).toBe(false)
  })
  it('en vuelo no se cambia a gafas de la otra tecnología (CNL-14)', () => {
    const p = pinta({ 4: [u('Yo', 'digital', true)] }, { piar_gafas: 'hdzero' })
    expect(p.apagado('Analógico')).toBe(true)
    expect(p.apagado('DJI Vista')).toBe(false)
  })
  it('en un canal manda la tecnología del servidor, no las gafas de este dispositivo', () => {
    const { tarjetas } = pinta({ 1: [u('Yo', 'digital')], 4: [u('Ana', 'digital')] }, { piar_gafas: 'analogico' })
    expect(tarjetas[2]).toContain('Libre')
  })
})
