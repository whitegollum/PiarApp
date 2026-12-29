import { useState } from 'react'
import { Mail, Phone, Plus, Search } from 'lucide-react'
import { api } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { useApi } from '../lib/hooks'
import { Alerta, esDeDocumentos, Miembro, Socio } from '../lib/types'
import { useClub } from '../components/Club'
import { HojaFicha } from '../components/Ficha'
import { Formulario } from '../components/Formulario'
import { Retrato } from '../components/Pig'
import { Carga, Fila, Head, Hoja, Redondo, Seg, useAccion, useUI, Vacio } from '../components/ui'
import { fotoDe } from './Canales'

type Tab = 'activos' | 'inactivos' | 'pendientes'
interface Inv { email: string; estado: string; rol: string }
const rolDe = (m: Miembro) => m.rol === 'administrador' ? 'Administrador' : 'Socio'

export default function Socios() {
  const { ruta, base, id, admin, recargarSocios, socioDe } = useClub()
  const yo = useUsuario()
  const { pregunta, di } = useUI()
  const { hacer, ocupado } = useAccion()
  const [tab, setTab] = useState<Tab>('activos')
  const [q, setQ] = useState('')
  const [uid, setUid] = useState<number | null>(null)
  const [ficha, setFicha] = useState(false)
  const [invitar, setInvitar] = useState(false)
  const ms = useApi<Miembro[]>(`${ruta}/miembros${admin ? '?include_inactivos=true' : ''}`)
  const invs = useApi<Inv[]>(admin ? `${ruta}/miembros/invitaciones` : null)
  const al = useApi<{ alertas: Alerta[] }>(admin ? `/clubs/${id}/alertas?estado=activa&limit=200` : null)
  const deDocs = (u: number) => al.datos?.alertas.filter(a => a.usuario_id === u && esDeDocumentos(a)) ?? []
  const nAl = (u: number) => deDocs(u).length
  const pend = invs.datos?.filter(i => i.estado === 'pendiente') ?? []

  const nombre = (m: Miembro) => socioDe(m.usuario_id)?.nombre ?? m.usuario?.nombre_completo ?? 'Sin nombre'
  const sel = ms.datos?.find(m => m.usuario_id === uid)
  const s: Socio | undefined = sel && socioDe(sel.usuario_id)
  const cambiar = (fn: () => Promise<unknown>, hecho: string) => hacer(async () => { await fn(); await Promise.all([ms.recargar(), recargarSocios()]) }, hecho)

  return <section className="card"><Head t="Socios" volver={`${base}/mas`}>{admin && <Redondo p i={Plus} l="Invitar por email" on={() => setInvitar(true)} />}</Head>
    {admin && <Seg v={tab} on={setTab} o={[['activos', 'Activos'], ['inactivos', 'Inactivos'], ['pendientes', 'Invitados']]} />}
    {tab === 'pendientes' ? pend.length ? pend.map((i, n) => <Fila key={n} i={Mail} t={i.email} d="Invitación enviada" />) : <Vacio>No hay invitaciones pendientes.</Vacio>
      : <Carga de={ms}>{l => {
        const v = l.filter(m => (m.estado === 'activo') === (tab === 'activos') && nombre(m).toLowerCase().includes(q.trim().toLowerCase())).sort((a, b) => nombre(a).localeCompare(nombre(b), 'es'))
        return <>{l.length > 8 && <label className="search"><Search size={20} /><input type="search" aria-label="Buscar socio" placeholder="Buscar socio" value={q} onChange={e => setQ(e.target.value)} /></label>}
          {v.length ? <div className="grid">{v.map(m => <button type="button" className="tile" key={m.id} onClick={() => setUid(m.usuario_id)}><span className="pic"><Retrato uid={m.usuario_id} socioId={fotoDe(socioDe(m.usuario_id))} /></span>{nAl(m.usuario_id) > 0 && <span className="badge tag redb">{nAl(m.usuario_id)} {nAl(m.usuario_id) > 1 ? 'alertas' : 'alerta'}</span>}<b>{nombre(m)}</b><span className="mute sm">{m.usuario_id === yo.id ? 'Tú' : rolDe(m)}</span></button>)}</div> : <Vacio>{q ? 'Nadie con ese nombre.' : 'No hay nadie aquí.'}</Vacio>}</>
      }}</Carga>}

    {sel && !ficha && <Hoja t={nombre(sel)} cerrar={() => setUid(null)}>
      <span className="ava" style={{ width: 110, height: 110, marginBottom: 14 }}><Retrato uid={sel.usuario_id} socioId={fotoDe(s)} /></span>
      <p className="mute">{rolDe(sel)}{sel.estado !== 'activo' && ', inactivo'}{!!s?.especialidades?.length && ` · ${s.especialidades.join(', ')}`}</p>
      {(admin || sel.usuario_id === yo.id) && <>{(s?.email ?? sel.usuario?.email) && <Fila i={Mail} t={s?.email ?? sel.usuario?.email} />}{s?.telefono && <Fila i={Phone} t={s.telefono} />}</>}
      {admin && deDocs(sel.usuario_id).map(a => <p className="warn" key={a.id}>{a.titulo}</p>)}
      <div className="g8 mt">
        {(admin || sel.usuario_id === yo.id) && <button type="button" className="btn a w" onClick={() => setFicha(true)}>{s ? 'Editar ficha' : 'Crear ficha de socio'}</button>}
        {admin && sel.usuario_id !== yo.id && <>
          {sel.estado === 'activo' && <button type="button" className="btn w" disabled={ocupado} onClick={async () => { const a = sel.rol === 'administrador'; if (await pregunta(a ? `${nombre(sel)} dejará de administrar el club.` : `${nombre(sel)} podrá gestionar todo el club.`, a ? 'Quitar permisos' : 'Hacer administrador')) cambiar(() => api.put(`${ruta}/miembros/${sel.usuario_id}/rol`, { rol: a ? 'socio' : 'administrador' }), 'Permisos cambiados') }}>{sel.rol === 'administrador' ? 'Quitar de administrador' : 'Hacer administrador'}</button>}
          {sel.rol !== 'administrador' && <button type="button" className="btn w" disabled={ocupado} onClick={() => cambiar(() => api.put(`${ruta}/miembros/${sel.usuario_id}/estado`, { estado: sel.estado === 'activo' ? 'inactivo' : 'activo' }), sel.estado === 'activo' ? 'Desactivado' : 'Activado')}>{sel.estado === 'activo' ? 'Desactivar' : 'Activar'}</button>}
          {s && <button type="button" className="btn r w" disabled={ocupado} onClick={async () => { if (await pregunta(`Se borrarán los datos y la foto de socio de ${nombre(sel)}. Seguirá siendo miembro. No se puede deshacer.`, 'Borrar ficha')) cambiar(() => api.del(`/socios/${s.id}`), 'Ficha borrada') }}>Borrar ficha de socio</button>}
          {sel.estado !== 'activo' && <button type="button" className="btn r w" disabled={ocupado} onClick={async () => { if (await pregunta(`${nombre(sel)} perderá el acceso al club.`, 'Quitar') && await cambiar(() => api.del(`${ruta}/miembros/${sel.usuario_id}`), 'Ya no está en el club')) setUid(null) }}>Quitar del club</button>}
        </>}
      </div></Hoja>}
    {sel && ficha && <HojaFicha clubId={id} uid={sel.usuario_id} nombre={nombre(sel)} email={sel.usuario?.email ?? ''} socio={s} cerrar={() => setFicha(false)} hecho={recargarSocios} />}
    {invitar && <Hoja t="Invitar al club" cerrar={() => setInvitar(false)}><Formulario campos={[{ k: 'emails', l: 'Emails', t: 'area', req: true, ph: 'ana@ejemplo.com, luis@ejemplo.com', ayuda: 'Puedes poner varios, separados por comas o en líneas distintas.' }]} boton="Enviar invitación" enviar={async v => {
      const email = String(v.emails).split(/[\s,;]+/).filter(Boolean).join(',')
      const r = await api.post<{ exitosos: number; errores: { email: string; error: string }[] | null; sin_correo?: string[] }>(`${ruta}/miembros/invitar`, { email })
      await invs.recargar()
      const avisos = [
        r.errores?.length ? `No se pudo invitar a ${r.errores.map(e => `${e.email} (${e.error})`).join(', ')}.` : '',
        r.sin_correo?.length ? `No ha salido el correo a ${r.sin_correo.join(', ')}. Verán la invitación al entrar en PiarApp con ese correo. Para reenviarlo, invítales otra vez.` : '',
      ].filter(Boolean)
      if (avisos.length) throw new Error(`Invitaciones creadas: ${r.exitosos}. ${avisos.join(' ')}`)
      di(r.exitosos === 1 ? 'Invitación enviada' : `${r.exitosos} invitaciones enviadas`); setInvitar(false); setTab('pendientes')
    }} /></Hoja>}
  </section>
}
