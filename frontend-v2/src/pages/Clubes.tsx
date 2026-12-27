import { Link, Navigate, useLocation } from 'react-router-dom'
import { ChevronRight, Plus } from 'lucide-react'
import { api } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { larga } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Club, InvitacionPendiente } from '../lib/types'
import { useState } from 'react'
import { Formulario } from '../components/Formulario'
import { Ava, Escena, Hocico } from '../components/Pig'
import { Carga, Head, Hoja, Redondo, useAccion, Vacio } from '../components/ui'

export default function Clubes() {
  const yo = useUsuario()
  const elegir = !!(useLocation().state as { elegir?: boolean } | null)?.elegir
  const clubes = useApi<Club[]>('/clubes')
  const invs = useApi<InvitacionPendiente[]>('/auth/invitaciones/pendientes')
  const { hacer, ocupado } = useAccion()
  const [crear, setCrear] = useState(false)

  // Con un solo club y nada pendiente se entra directamente
  if (clubes.datos?.length === 1 && !elegir && !invs.cargando && !invs.datos?.length) return <Navigate to={`/clubes/${clubes.datos[0].id}`} replace />

  const responder = (i: InvitacionPendiente, que: 'aceptar' | 'rechazar') => hacer(async () => {
    await api.post(`/auth/invitaciones/${que}/${i.token}`)
    await Promise.all([invs.recargar(), clubes.recargar()])
  }, que === 'aceptar' ? 'Ya eres parte del club' : 'Invitación rechazada')

  return <>
    <div className="top"><span className="logo"><Hocico /></span><span className="sp" /><Link to="/perfil" aria-label="Tu perfil"><Ava uid={yo.id} /></Link></div>
    <div className="stack">
      {invs.datos?.map(i => <section className="card" key={i.id}><h2>Te invitan a {i.club?.nombre ?? 'un club'}</h2><p className="mute sm" style={{ margin: '6px 0 16px' }}>Caduca el {larga(i.fecha_vencimiento)}</p>
        <div className="btns"><button className="btn o" disabled={ocupado} onClick={() => responder(i, 'rechazar')}>Rechazar</button><button className="btn a" disabled={ocupado} onClick={() => responder(i, 'aceptar')}>Aceptar</button></div></section>)}
      <section className="card"><Head t="Tus clubes">{yo.es_superadmin && <Redondo p i={Plus} l="Crear club" on={() => setCrear(true)} />}</Head>
        <Carga de={clubes}>{cs => cs.length ? <div className="list d2">{cs.map(c => <Link className="item" key={c.id} to={`/clubes/${c.id}`}><span className="thumb">{c.logo_url ? <img src={c.logo_url} alt="" /> : <Escena n={c.id} />}</span><span className="t"><h3>{c.nombre}</h3>{c.descripcion && <p>{c.descripcion}</p>}</span><ChevronRight size={20} /></Link>)}</div>
          : <Vacio>Todavía no estás en ningún club. Pide a un administrador que te invite con el email {yo.email}.</Vacio>}</Carga>
      </section>
    </div>
    {crear && <Hoja t="Crear club" cerrar={() => setCrear(false)}><Formulario boton="Crear club" campos={[
      { k: 'nombre', l: 'Nombre', req: true, largo: [3, 100] },
      { k: 'slug', l: 'Identificador', req: true, largo: [3, 50], ayuda: 'Corto y sin espacios, por ejemplo cerdos-voladores' },
      { k: 'descripcion', l: 'Descripción', t: 'area', largo: [0, 500] }]}
      enviar={async v => { await api.post('/clubes', { ...v, descripcion: v.descripcion || null }); setCrear(false); await clubes.recargar() }} /></Hoja>}
  </>
}
