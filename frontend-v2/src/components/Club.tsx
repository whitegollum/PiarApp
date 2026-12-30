import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { Link, Navigate, Outlet, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { CAMBIADA, EsYo, MiCanal, miCanal } from '../lib/canales'
import { useApi, useSondeo } from '../lib/hooks'
import type { CanalesPanel, Club, Socio, Tecnologia } from '../lib/types'
import { Aviso, Huesos, useUI } from './ui'

interface ClubCtx {
  id: number; base: string; ruta: string; club: Club; admin: boolean; recargarClub: () => Promise<void>; recargarSocios: () => Promise<void>
  socioDe: (uid: number) => Socio | undefined
  panel: CanalesPanel | null; sinSenal: boolean; mio: MiCanal | null; esYo: EsYo
  entrar: (canal: number, sub: string | null, tecnologia: Tecnologia) => Promise<void>; cambiarTecnologia: (t: Tecnologia) => Promise<boolean>; dejar: () => Promise<void>; volar: () => Promise<void>; refrescar: () => Promise<void>
}
const Ctx = createContext<ClubCtx | null>(null)
export function useClub() { const c = useContext(Ctx); if (!c) throw new Error('useClub necesita ClubMarco'); return c }

/** Carga el club, tu rol y el panel de canales, que se comparte entre todas sus pantallas. */
export function ClubMarco() {
  const { clubId } = useParams()
  const ruta = `/clubes/${clubId}`
  const club = useApi<Club>(ruta)
  const rol = useApi<{ rol: string }>(`/clubes/mi-rol/${clubId}`)

  if (club.error && !club.datos) {
    const fuera = [403, 404].includes(club.error.status)
    if (fuera) localStorage.removeItem('piar_club')
    return <section className="card"><Aviso>{fuera ? 'No tienes acceso a este club o ya no existe.' : club.error.texto}</Aviso>
      {fuera ? <Link className="btn" to="/" state={{ elegir: true }}>Ver mis clubes</Link> : <button className="btn" onClick={() => { club.recargar(); rol.recargar() }}>Reintentar</button>}</section>
  }
  if (!club.datos || rol.cargando) return <section className="card"><Huesos n={4} /></section>
  return <Dentro key={clubId} club={club.datos} recargarClub={club.recargar} rol={rol.datos?.rol} ruta={ruta} />
}

function Dentro({ club, rol, ruta, recargarClub }: { club: Club; rol?: string; ruta: string; recargarClub: () => Promise<void> }) {
  const yo = useUsuario()
  const { di, falla } = useUI()
  const admin = rol === 'administrador' || !!yo.es_superadmin
  const socios = useApi<Socio[]>(`/socios/?club_id=${club.id}`)
  const [panel, setPanel] = useState<CanalesPanel | null>(null)
  const [sinSenal, setSinSenal] = useState(false)

  const refrescar = useCallback(async () => {
    try { setPanel(await api.get<CanalesPanel>(`${ruta}/canales`)); setSinSenal(false) } catch { setSinSenal(true) }
  }, [ruta])
  useEffect(() => { refrescar() }, [refrescar])
  useSondeo(refrescar, 5000)

  const esYo = useCallback<EsYo>(u => !u.es_invitado && u.usuario_id === yo.id, [yo.id])
  const mio = useMemo(() => panel && miCanal(panel.canales, esYo), [panel, esYo])

  useEffect(() => {
    document.documentElement.toggleAttribute('data-volando', !!mio?.volando)
    return () => document.documentElement.removeAttribute('data-volando')
  }, [mio?.volando])

  const accion = useCallback(async (fn: () => Promise<CanalesPanel>, hecho?: string) => {
    try { setPanel(await fn()); setSinSenal(false); if (hecho) di(hecho); return true } catch (e) { falla(e); refrescar(); return false }
  }, [di, falla, refrescar])

  const mapa = useMemo(() => new Map(socios.datos?.map(s => [s.usuario_id, s])), [socios.datos])
  const valor = useMemo<ClubCtx>(() => ({
    id: club.id, base: ruta, ruta, club, admin, recargarClub, recargarSocios: socios.recargar, socioDe: uid => mapa.get(uid), panel, sinSenal, mio, esYo, refrescar,
    async entrar(canal, sub, tecnologia) {
      if (mio?.volando) { di('Aterriza antes de cambiar de canal'); return }
      await accion(async () => {
        // La API exige salir del canal anterior antes de entrar en otro
        if (mio) await api.post(`${ruta}/canales/${mio.canal}/liberar`)
        return api.post<CanalesPanel>(`${ruta}/canales/${canal}/ocupar`, { sub_canal: sub, tecnologia })
      }, 'Ya estás en el canal')
    },
    cambiarTecnologia: tecnologia => accion(() => api.post(`${ruta}/canales/tecnologia`, { tecnologia }), CAMBIADA[tecnologia]),
    async dejar() { if (mio) await accion(() => api.post(`${ruta}/canales/${mio.canal}/liberar`), 'Has dejado el canal') },
    async volar() { if (mio) await accion(() => api.post(`${ruta}/canales/${mio.canal}/vuelo`), mio.volando ? 'Has aterrizado' : 'Estás en vuelo') },
  }), [club, ruta, admin, recargarClub, socios.recargar, mapa, panel, sinSenal, mio, esYo, refrescar, accion, di])

  return <Ctx.Provider value={valor}><Outlet /></Ctx.Provider>
}

export function SoloAdmin() {
  const { admin, base } = useClub()
  return admin ? <Outlet /> : <Navigate to={base} replace />
}
