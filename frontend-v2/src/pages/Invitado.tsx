import { useCallback, useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Pencil } from 'lucide-react'
import { api } from '../lib/api'
import { CAMBIADA, EsYo, miCanal } from '../lib/canales'
import { useSondeo } from '../lib/hooks'
import type { PanelInvitado, SesionInvitado } from '../lib/types'
import { Formulario } from '../components/Formulario'
import { PanelCanales } from '../components/PanelCanales'
import { Ava, Hocico } from '../components/Pig'
import { Hoja, useUI } from '../components/ui'

const publico = { publico: true }

/** Panel de canales para quien llega por el QR, sin cuenta. */
export default function Invitado() {
  const { tokenQr } = useParams()
  const clave = `invitado_token_qr_${tokenQr}`
  const { di, falla } = useUI()
  const [s, setS] = useState<SesionInvitado | null>(null)
  const [panel, setPanel] = useState<PanelInvitado | null>(null)
  const [sinSenal, setSinSenal] = useState(false)
  const [nombre, setNombre] = useState(false)
  const ruta = s && `/invitados/${s.token}/clubes/${s.club_id}`

  const refrescar = useCallback(async () => {
    if (!ruta) return
    try { setPanel(await api.get<PanelInvitado>(`${ruta}/canales`, publico)); setSinSenal(false) } catch { setSinSenal(true) }
  }, [ruta])
  useEffect(() => { refrescar() }, [refrescar])
  useSondeo(refrescar, 5000, !!s)

  const esYo = useCallback<EsYo>((u, canal) => u.es_invitado && canal === panel?.mi_canal && u.nombre === panel.mi_nombre && u.sub_canal === panel.mi_sub_canal, [panel])
  const mio = useMemo(() => panel && miCanal(panel.canales, esYo), [panel, esYo])
  useEffect(() => { document.documentElement.toggleAttribute('data-volando', !!panel?.en_vuelo); return () => document.documentElement.removeAttribute('data-volando') }, [panel?.en_vuelo])

  const accion = async (fn: () => Promise<PanelInvitado>, hecho: string) => { try { setPanel(await fn()); setSinSenal(false); di(hecho); return true } catch (e) { falla(e); refrescar(); return false } }

  if (!s) return <main id="app" className="fuera"><div className="login"><section className="card"><span style={{ width: 74, display: 'block', marginBottom: 18 }}><Hocico /></span><h1>Vuela con nosotros</h1><p className="mute" style={{ margin: '8px 0 18px' }}>Mira qué canales están libres y ocupa el tuyo. No necesitas cuenta.</p>
    <Formulario campos={[{ k: 'nombre', l: 'Tu nombre', largo: [0, 30], ayuda: 'Si lo dejas vacío te ponemos uno.' }]} boton="Ver canales" enviar={async v => {
      const r = await api.post<SesionInvitado>('/invitados/unirse', { token_qr: tokenQr, nombre: v.nombre?.trim() || null, token_existente: localStorage.getItem(clave) }, publico)
      localStorage.setItem(clave, r.token); setS(r)
    }} /></section></div></main>

  return <main id="app" className="fuera" style={{ maxWidth: 760 }}>
    <div className="top"><span className="logo"><Hocico /></span><span className="sp" /><button type="button" className="pill" onClick={() => setNombre(true)}>{panel?.mi_nombre ?? s.nombre}<Pencil size={18} /></button></div>
    <PanelCanales panel={panel} sinSenal={sinSenal} mio={mio} esYo={esYo} refrescar={refrescar} retrato={<Ava uid={3} />}
      entrar={async (c, sub, tecnologia) => {
        if (mio?.volando) return di('Aterriza antes de cambiar de canal')
        await accion(async () => { if (mio) await api.post(`${ruta}/liberar`, undefined, publico); return api.post(`${ruta}/canales/${c}/ocupar`, { sub_canal: sub, tecnologia }, publico) }, 'Ya estás en el canal')
      }}
      cambiarTecnologia={tecnologia => accion(() => api.post(`${ruta}/tecnologia`, { tecnologia }, publico), CAMBIADA[tecnologia])}
      dejar={() => accion(() => api.post(`${ruta}/liberar`, undefined, publico), 'Has dejado el canal')}
      volar={() => accion(() => api.post(`${ruta}/vuelo`, undefined, publico), mio?.volando ? 'Has aterrizado' : 'Estás en vuelo')} />
    {nombre && <Hoja t="Cambia tu nombre" cerrar={() => setNombre(false)}><Formulario inicial={{ nombre: (panel?.mi_nombre ?? '').replace(/^Cerdo /, '') }} campos={[{ k: 'nombre', l: 'Nombre', largo: [0, 30] }]} boton="Guardar" enviar={async v => { await api.patch(`${ruta}/nombre`, { nombre: v.nombre?.trim() || null }, publico); await refrescar(); setNombre(false) }} /></Hoja>}
  </main>
}
