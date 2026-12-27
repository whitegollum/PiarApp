import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeftRight, BellRing, Download, ExternalLink, FileText, IdCard, Lock, LogOut, Mail, Pencil } from 'lucide-react'
import { api, descargar } from '../lib/api'
import { useAuth, useUsuario } from '../lib/auth'
import { useApi } from '../lib/hooks'
import { Alerta, esDeDocumentos, Socio, Usuario } from '../lib/types'
import { HojaFicha } from '../components/Ficha'
import { Formulario } from '../components/Formulario'
import { Ava } from '../components/Pig'
import { Aviso, Head, Hoja, Interruptor, Opcion, useAccion, useUI } from '../components/ui'

const RESUMEN: [string, string][] = [['daily', 'Diario'], ['weekly', 'Semanal'], ['never', 'Nunca']]

export default function Perfil() {
  const yo = useUsuario()
  const { salir, actualizar } = useAuth()
  const { di } = useUI()
  const { hacer } = useAccion()
  const [hoja, setHoja] = useState<'nombre' | 'clave' | 'resumen' | 'ficha' | null>(null)
  const club = localStorage.getItem('piar_club')
  const socios = useApi<Socio[]>(club ? `/socios/?club_id=${club}` : null)
  const alertas = useApi<Alerta[]>('/alertas/mis-alertas')
  const ficha = socios.datos?.find(s => s.usuario_id === yo.id)
  const guardar = async (d: object) => actualizar({ ...yo, ...await api.put<Usuario>('/auth/usuarios/me', d) })
  const cerrar = () => setHoja(null)
  return <div className="cols stack">
    <section className="card"><Head t="Tu perfil" />
      {alertas.datos?.map(a => <Aviso key={a.id} ok={!esDeDocumentos(a)}>{a.titulo}{a.descripcion && <span className="sm" style={{ display: 'block', fontWeight: 500 }}>{a.descripcion}</span>}</Aviso>)}
      <div className="acct"><div style={{ display: 'flex', gap: 12, alignItems: 'center' }}><Ava uid={yo.id} socioId={ficha?.tiene_foto ? ficha.id : undefined} /><div style={{ minWidth: 0 }}><b>{yo.nombre_completo}</b><div className="sm txt" style={{ color: '#e2dcff' }}>{yo.email}</div></div></div>
        <div className="rail">
          {club && socios.datos && <button type="button" className="mini" onClick={() => setHoja('ficha')}><IdCard size={20} />Ficha y foto</button>}
          <Link className="mini" to={club ? `/clubes/${club}/documentacion` : '/perfil/documentacion'}><FileText size={20} />Documentos</Link>
          <button type="button" className="mini" onClick={() => setHoja('clave')}><Lock size={20} />Contraseña</button>
          <button type="button" className="mini" onClick={() => hacer(async () => descargar(new Blob([JSON.stringify(await api.get('/auth/usuarios/me/export'), null, 2)], { type: 'application/json' }), 'mis-datos-piarapp.json'), 'Datos descargados')}><Download size={20} />Mis datos</button>
        </div></div>
      <Link className="btn w" style={{ marginTop: 12 }} to="/" state={{ elegir: true }}><ArrowLeftRight size={20} />Cambiar de club</Link>
    </section>
    <section className="card"><div className="head"><h2>Ajustes</h2></div>
      <Opcion i={Pencil} t="Nombre" v={yo.nombre_completo} on={() => setHoja('nombre')} />
      <Interruptor i={BellRing} t="Notificaciones" v={yo.notifications_enabled ?? true} on={v => hacer(() => guardar({ notifications_enabled: v }))} />
      <Opcion i={Mail} t="Resumen por email" v={RESUMEN.find(r => r[0] === yo.email_digest)?.[1]} on={() => setHoja('resumen')} />
      {yo.es_superadmin && import.meta.env.VITE_CLASSIC_URL && <Opcion i={ExternalLink} t="Administración global" v="Versión clásica" href={`${import.meta.env.VITE_CLASSIC_URL}/admin`} />}
      <Opcion i={LogOut} t="Cerrar sesión" on={salir} />
    </section>
    {hoja === 'nombre' && <Hoja t="Tu nombre" cerrar={cerrar}><Formulario inicial={{ nombre_completo: yo.nombre_completo }} campos={[{ k: 'nombre_completo', l: 'Nombre completo', req: true }]} boton="Guardar" enviar={async v => { await guardar({ nombre_completo: v.nombre_completo }); cerrar() }} /></Hoja>}
    {hoja === 'resumen' && <Hoja t="Resumen por email" cerrar={cerrar}><Formulario inicial={{ email_digest: yo.email_digest ?? 'weekly' }} campos={[{ k: 'email_digest', l: 'Cada cuánto', t: 'lista', o: RESUMEN }]} boton="Guardar" enviar={async v => { await guardar({ email_digest: v.email_digest }); cerrar() }} /></Hoja>}
    {hoja === 'clave' && <Hoja t="Cambiar contraseña" cerrar={cerrar}><Formulario campos={[{ k: 'actual', l: 'Contraseña actual', t: 'password', req: true, auto: 'current-password' }, { k: 'nueva', l: 'Contraseña nueva', t: 'password', req: true, largo: [8, 200], auto: 'new-password', ayuda: 'Al menos 8 caracteres' }, { k: 'repite', l: 'Repite la nueva', t: 'password', req: true, auto: 'new-password' }]} boton="Cambiar contraseña" enviar={async v => {
      if (v.nueva !== v.repite) throw new Error('Las contraseñas no coinciden.')
      await api.post(`/auth/usuarios/${encodeURIComponent('cambiar-contraseña')}`, { contraseña_actual: v.actual, contraseña_nueva: v.nueva }); di('Contraseña cambiada'); cerrar()
    }} /></Hoja>}
    {hoja === 'ficha' && club && <HojaFicha clubId={Number(club)} uid={yo.id} nombre={yo.nombre_completo} email={yo.email} socio={ficha} cerrar={cerrar} hecho={socios.recargar} />}
  </div>
}
