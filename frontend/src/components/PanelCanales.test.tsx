import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CanalesService, CanalUsuario, Tecnologia } from '../services/canalesService'
import { InvitadosService } from '../services/invitadosService'
import type { FpvSystem } from '../utils/fpvSystems'
import PanelCanales from './PanelCanales'
import TablaFrecuenciasModal from './TablaFrecuenciasModal'

const u = (nombre: string, tecnologia: Tecnologia | null, en_vuelo = false): CanalUsuario => ({ usuario_id: nombre.length, nombre, en_vuelo, es_invitado: false, sub_canal: null, tecnologia })

let guardado: Record<string, string>
beforeEach(() => {
  guardado = {}
  vi.stubGlobal('localStorage', { getItem: (k: string) => guardado[k] ?? null, setItem: (k: string, v: string) => { guardado[k] = v } })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

function pinta(en: Record<number, CanalUsuario[]>, gafas?: FpvSystem, acepta = true) {
  if (gafas) guardado.piar_gafas = gafas
  const canales = [1, 2, 3, 4, 5, 6, 7, 8].map(n => ({ canal_numero: n, usuarios: en[n] ?? [], en_vuelo: false, piloto_volando: null }))
  const hace = { onOcupar: vi.fn(async () => {}), onLiberar: vi.fn(async () => {}), onToggleVuelo: vi.fn(async () => {}), onCambiarTecnologia: vi.fn(async () => acepta) }
  render(<PanelCanales panel={{ canales }} esYo={x => x.nombre === 'Yo'} {...hace} />)
  return hace
}
const canal = (etiqueta: string) => screen.getByRole('group', { name: etiqueta })
const boton = (nombre: string, donde?: HTMLElement) => (donde ? within(donde) : screen).getByRole('button', { name: nombre })

describe('panel de canales', () => {
  it('sin elegir gafas se ven los canales, pero no se entra (CNL-12)', () => {
    guardado.piar_fpv_system = 'raceband'
    pinta({})
    expect(screen.getByText(/Elige tus gafas/)).toBeInTheDocument()
    expect(boton('Entrar en canal', canal('R1'))).toBeDisabled()
    fireEvent.click(boton('HDZero'))
    return waitFor(() => {
      expect(boton('Entrar en canal', canal('R1'))).toBeEnabled()
      expect(guardado).toEqual({ piar_fpv_system: 'raceband', piar_gafas: 'hdzero' })
    })
  })
  it('quien ya estaba dentro despega y sale aunque no haya elegido', () => {
    pinta({ 4: [u('Yo', null)] })
    expect(boton('A volar')).toBeEnabled()
    expect(boton('Salir')).toBeEnabled()
  })
  it('un canal con interferencias se ve ocupado, con quién y dónde, y se puede entrar (CNL-15, CNL-18, CNL-20)', () => {
    const { onOcupar } = pinta({ 4: [u('Ana', 'digital', true)] }, 'analogico')
    expect(canal('R4')).toHaveTextContent(/Ana.*digital/)
    for (const c of ['R3', 'R5']) {
      expect(canal(c)).toHaveTextContent('Ocupado')
      expect(canal(c)).toHaveTextContent('Interferencias con Ana (canal R4), en vuelo')
      expect(canal(c).querySelector('.canal-interferencia svg')).not.toBeNull()
    }
    for (const c of ['R2', 'R6']) expect(canal(c)).toHaveTextContent('canal libre')
    fireEvent.click(boton('Entrar en canal', canal('R3')))
    expect(onOcupar).toHaveBeenCalledWith(3, null, 'analogico')
    return waitFor(() => expect(boton('Entrar en canal', canal('R3'))).toBeEnabled())
  })
  it('entre dos digitales no cambia nada (CNL-17)', () => {
    pinta({ 4: [u('Ana', 'digital')] }, 'hdzero')
    expect(canal('R3')).toHaveTextContent('canal libre')
  })
  it('una interferencia posible no se da por ocupada ni por libre (CNL-28)', () => {
    pinta({ 4: [u('Ana', null)] }, 'analogico')
    expect(canal('R3')).toHaveTextContent('Posibles interferencias con Ana')
    expect(canal('R3')).not.toHaveTextContent(/Ocupado|libre/)
  })
  it('no deja despegar con un vecino que interfiere en el aire (CNL-20, CNL-25)', () => {
    pinta({ 4: [u('Yo', 'digital')], 6: [], 5: [u('Ana', 'analogico', true)] }, 'dji')
    expect(screen.getByRole('alert')).toHaveTextContent('Ana está volando en el canal CH5 y te interfiere. No despegues.')
    expect(boton('A volar')).toBeDisabled()
  })
  it('aterrizar se puede siempre, y se pide (CNL-20)', () => {
    pinta({ 4: [u('Yo', 'analogico', true)], 5: [u('Ana', 'digital', true)] }, 'analogico')
    expect(screen.getByRole('alert')).toHaveTextContent('Aterriza cuanto antes.')
    expect(boton('Aterrizar')).toBeEnabled()
  })
  it('se puede aterrizar aunque las gafas elegidas no tengan ese canal (CNL-6)', () => {
    pinta({ 3: [u('Yo', 'digital', true)] }, 'o3')
    expect(canal('Canal 3')).not.toHaveClass('canal-no-disponible')
    expect(boton('Aterrizar', canal('Canal 3'))).toBeEnabled()
  })
  it('con el vecino en tierra avisa y deja despegar (CNL-21)', () => {
    pinta({ 4: [u('Yo', 'analogico')], 5: [u('Ana', 'digital')] }, 'analogico')
    expect(canal('R4')).toHaveTextContent('Interferencias con Ana (canal R5)')
    expect(boton('A volar')).toBeEnabled()
  })
  it('en vuelo no se cambia a gafas de la otra tecnología (CNL-14)', () => {
    pinta({ 4: [u('Yo', 'digital', true)] }, 'hdzero')
    expect(boton('Analógico')).toBeDisabled()
    expect(boton('Walksnail')).toBeEnabled()
  })
  it('en un canal, avisa al servidor solo si cambia la tecnología (CNL-14)', async () => {
    const { onCambiarTecnologia } = pinta({ 4: [u('Yo', 'digital')] }, 'hdzero')
    fireEvent.click(boton('Walksnail'))
    await waitFor(() => expect(guardado.piar_gafas).toBe('walksnail'))
    expect(onCambiarTecnologia).not.toHaveBeenCalled()
    fireEvent.click(boton('Analógico'))
    await waitFor(() => expect(guardado.piar_gafas).toBe('analogico'))
    expect(onCambiarTecnologia).toHaveBeenCalledWith('analogico')
  })
  it('si el servidor rechaza el cambio, se quedan las gafas de antes (CNL-14)', async () => {
    pinta({ 4: [u('Yo', 'digital')] }, 'hdzero', false)
    fireEvent.click(boton('Analógico'))
    await waitFor(() => expect(boton('Analógico')).toBeEnabled())
    expect(guardado.piar_gafas).toBe('hdzero')
  })
})

it('en la tabla, los tres sistemas de RaceBand comparten columna (CNL-11)', () => {
  render(<TablaFrecuenciasModal onClose={() => {}} />)
  expect(screen.getAllByRole('columnheader').map(c => c.textContent)).toEqual(['Analógico, O4 (Race) y HDZero', 'DJI Vista / Air Unit', 'DJI O3 (FCC)', 'DJI O4 (FCC)', 'Walksnail'])
})

it('socios e invitados dicen su tecnología al entrar y al cambiar de gafas (CNL-13, CNL-26)', async () => {
  const fetch = vi.fn(async (_url: string, _opciones: RequestInit) => new Response('{}', { status: 200 }))
  vi.stubGlobal('fetch', fetch)
  await CanalesService.ocuparCanal(7, 4, null, 'digital')
  await CanalesService.cambiarTecnologia(7, 'analogico')
  await InvitadosService.ocuparCanal('pase', 7, 5, 'O4-5', 'digital')
  await InvitadosService.cambiarTecnologia('pase', 7, 'analogico')
  expect(fetch.mock.calls.map(([url, o]) => [url.split('/api')[1], JSON.parse(o.body as string)])).toEqual([
    ['/clubes/7/canales/4/ocupar', { sub_canal: null, tecnologia: 'digital' }],
    ['/clubes/7/canales/tecnologia', { tecnologia: 'analogico' }],
    ['/invitados/pase/clubes/7/canales/5/ocupar', { sub_canal: 'O4-5', tecnologia: 'digital' }],
    ['/invitados/pase/clubes/7/tecnologia', { tecnologia: 'analogico' }],
  ])
})
