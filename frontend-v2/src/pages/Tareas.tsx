import { ReactNode, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Check, Pencil, Plus, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { corta, diasHasta, larga } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Periodo, PuestoRanking, Tarea } from '../lib/types'
import { useClub } from '../components/Club'
import { Campo, Formulario, nulo, numero } from '../components/Formulario'
import { Ava } from '../components/Pig'
import { Aviso, Carga, Head, Hoja, Redondo, useAccion, useUI, Vacio } from '../components/ui'
import { fotoDe } from './Canales'

const ESTADO: Record<string, string> = { abierta: 'Abierta', en_progreso: 'En marcha', completada: 'Completada', rechazada: 'Rechazada', expirada: 'Fuera de plazo' }
const viva = (t: Tarea) => t.estado === 'abierta' || t.estado === 'en_progreso'

function Pestanas({ en }: { en: 'tareas' | 'ranking' }) {
  const { base } = useClub()
  return <div className="seg">{(['tareas', 'ranking'] as const).map(k => <Link key={k} to={`${base}/${k}`} replace className={k === en ? 'on' : ''} aria-current={k === en ? 'page' : undefined}>{k === 'tareas' ? 'Tareas' : 'Ranking'}</Link>)}</div>
}

function Apuntarse({ t, hecho, ancho }: { t: Tarea; hecho: () => Promise<unknown>; ancho?: boolean }) {
  const { ruta } = useClub()
  const yo = useUsuario()
  const { hacer, ocupado } = useAccion()
  if (!viva(t)) return null
  const dentro = t.participantes.some(p => p.usuario_id === yo.id), lleno = !!t.max_participantes && t.num_participantes >= t.max_participantes
  const url = `${ruta}/tareas-comunitarias/${t.id}/inscribirse`
  return <button type="button" className={`btn ${dentro ? 'g' : 'a'}${ancho ? ' w' : ''}`} disabled={ocupado || (lleno && !dentro)} title={dentro ? 'Pulsa para borrarte' : undefined}
    onClick={() => hacer(async () => { await (dentro ? api.del(url) : api.post(url)); await hecho() }, dentro ? 'Ya no estás en la tarea' : 'Te has apuntado a la tarea')}>
    {dentro ? <><Check size={20} />Apuntado</> : lleno ? 'Sin plazas' : 'Apuntarme'}</button>
}
const Resumen = ({ t }: { t: Tarea }) => <span className="mute sm">Prioridad {t.prioridad}{t.fecha_limite && <span className={viva(t) && diasHasta(t.fecha_limite) < 0 ? 'red' : ''}> · hasta el {corta(t.fecha_limite)}</span>}<br />{t.num_participantes}{t.max_participantes ? ` de ${t.max_participantes} plazas` : t.num_participantes === 1 ? ' persona' : ' personas'}</span>

export default function Tareas() {
  const { ruta, base, admin } = useClub()
  const ts = useApi<Tarea[]>(`${ruta}/tareas-comunitarias`)
  return <section className="card"><Head t="Tareas">{admin && <Redondo p i={Plus} l="Crear tarea" to={`${base}/tareas/crear`} />}</Head><Pestanas en="tareas" />
    <Carga de={ts}>{l => l.length ? <div className="list d2" style={{ gap: 12 }}>{[...l].sort((a, b) => Number(viva(b)) - Number(viva(a))).map(t => <article className="ev" key={t.id}>
      <Link className="g8" to={`${base}/tareas/${t.id}`}><span className="foot" style={{ alignItems: 'flex-start' }}><h3>{t.titulo}</h3><span className="tag gold num" style={{ flex: 'none' }}>{t.puntos} pts</span></span>{t.descripcion && <span className="mute sm txt">{t.descripcion}</span>}</Link>
      {viva(t) ? <div className="foot"><Resumen t={t} /><Apuntarse t={t} hecho={ts.recargar} /></div> : <p className={`sm ${t.estado === 'completada' ? 'mint' : 'mute'}`}>{ESTADO[t.estado] ?? t.estado}{t.estado === 'completada' && ', puntos asignados'}</p>}
    </article>)}</div> : <Vacio>No hay tareas todavía.</Vacio>}</Carga></section>
}

export function TareaDetalle() {
  const { id } = useParams()
  const { ruta, base, admin, socioDe } = useClub()
  const yo = useUsuario(), nav = useNavigate()
  const { pregunta } = useUI()
  const { hacer, ocupado } = useAccion()
  const [rechazar, setRechazar] = useState(false)
  const url = `${ruta}/tareas-comunitarias/${id}`, volver = `${base}/tareas`
  const ta = useApi<Tarea>(url)
  return <section className="card estrecho"><Carga de={ta}>{t => <>
    <Head t={t.titulo} volver={volver}>{admin && viva(t) && <Redondo i={Pencil} l="Editar tarea" to={`${volver}/${id}/editar`} />}</Head>
    <div className="foot"><span className="tag gold num">{t.puntos} puntos</span><span className="mute sm">{ESTADO[t.estado] ?? t.estado}{t.categoria && ` · ${t.categoria}`}</span></div>
    {t.motivo_rechazo && <div className="mt"><Aviso>Rechazada: {t.motivo_rechazo}</Aviso></div>}
    {t.descripcion && <p className="txt pre" style={{ margin: '16px 0' }}>{t.descripcion}</p>}
    <p style={{ margin: '16px 0' }}><Resumen t={t} /></p>
    <Apuntarse ancho t={t} hecho={ta.recargar} />
    <h2 style={{ margin: '22px 0 6px' }}>Quién la hace</h2>
    {t.participantes.length ? t.participantes.map(p => <div className="row" key={p.id}><Ava uid={p.usuario_id} socioId={fotoDe(socioDe(p.usuario_id))} /><span className="t"><b>{p.usuario_id === yo.id ? 'Tú' : p.nombre_usuario ?? 'Socio'}</b></span>{p.puntos_otorgados && <span className="tag mintb">+{t.puntos}</span>}</div>) : <Vacio>Nadie se ha apuntado todavía.</Vacio>}
    {admin && <div className="g8 mt">
      {viva(t) && t.participantes.length > 0 && <div className="btns"><button type="button" className="btn o" disabled={ocupado} onClick={() => setRechazar(true)}>Rechazar</button><button type="button" className="btn g" disabled={ocupado} onClick={async () => { if (await pregunta(`Se darán ${t.puntos} puntos a cada participante (${t.participantes.length}).`, 'Dar los puntos')) await hacer(async () => { await api.post(`${url}/aprobar`); await ta.recargar() }, 'Tarea aprobada') }}>Aprobar</button></div>}
      <button type="button" className="btn r w" disabled={ocupado} onClick={async () => { if (await pregunta(`Se borrará «${t.titulo}». Si ya dio puntos, los participantes los perderán. No se puede deshacer.`, 'Eliminar') && await hacer(() => api.del(url), 'Tarea eliminada')) nav(volver) }}><Trash2 size={20} />Eliminar tarea</button></div>}
  </>}</Carga>
    {rechazar && <Hoja t="Rechazar tarea" cerrar={() => setRechazar(false)}><Formulario campos={[{ k: 'motivo', l: 'Motivo', t: 'area', req: true, largo: [3, 500] }]} boton="Rechazar" enviar={async v => { await api.post(`${url}/rechazar`, { motivo: v.motivo }); await ta.recargar(); setRechazar(false) }} /></Hoja>}
  </section>
}

export function TareaForm() {
  const { id } = useParams()
  const { ruta, base } = useClub()
  const nav = useNavigate()
  const url = `${ruta}/tareas-comunitarias`, volver = id ? `${base}/tareas/${id}` : `${base}/tareas`
  const ta = useApi<Tarea>(id ? `${url}/${id}` : null)
  const campos: Campo[] = [
    { k: 'titulo', l: 'Título', req: true, largo: [3, 200], ph: 'Segar la pista' }, { k: 'descripcion', l: 'Descripción', t: 'area' },
    { k: 'puntos', l: 'Puntos', t: 'number', req: true, min: 0, medio: true }, { k: 'max_participantes', l: 'Plazas', t: 'number', min: 1, medio: true },
    { k: 'prioridad', l: 'Prioridad', t: 'lista', o: [['alta', 'Alta'], ['media', 'Media'], ['baja', 'Baja']] }, { k: 'categoria', l: 'Categoría', ph: 'Mantenimiento' },
    { k: 'fecha_limite', l: 'Fecha límite', t: 'datetime-local' },
  ]
  const t = ta.datos
  return <section className="card estrecho"><Head t={id ? 'Editar tarea' : 'Crear tarea'} volver={volver} />
    {id && !t ? <Carga de={ta}>{() => null}</Carga> : <Formulario campos={campos} inicial={t ? { ...t, fecha_limite: t.fecha_limite?.slice(0, 16) } : { prioridad: 'media', puntos: 10 }} boton={id ? 'Guardar cambios' : 'Crear tarea'} enviar={async v => {
      const datos = { titulo: v.titulo, descripcion: nulo(v.descripcion), puntos: Number(v.puntos), max_participantes: numero(v.max_participantes), prioridad: v.prioridad, categoria: nulo(v.categoria), fecha_limite: nulo(v.fecha_limite) }
      const r = await (id ? api.put<Tarea>(`${url}/${id}`, datos) : api.post<Tarea>(url, datos))
      nav(`${base}/tareas/${r.id}`, { replace: true })
    }} />}</section>
}

export function Ranking() {
  const { ruta, socioDe } = useClub()
  const yo = useUsuario()
  const [per, setPer] = useState('')
  const pers = useApi<Periodo[]>(`${ruta}/periodos-premios`)
  const rk = useApi<PuestoRanking[]>(`${ruta}/ranking${per && `/periodo/${per}`}`)
  const ava = (r: PuestoRanking) => <Ava uid={r.usuario_id} socioId={fotoDe(socioDe(r.usuario_id))} />
  const p = pers.datos?.find(x => String(x.id) === per)
  const alto = (r: PuestoRanking | undefined, c = ''): ReactNode => r ? <div className={c}>{ava(r)}<b>{r.usuario_id === yo.id ? 'Tú' : r.nombre.split(' ')[0]}</b><span className="mute sm num">{r.posicion}º · {r.puntos_totales} pts</span></div> : <span />
  return <section className="card"><Head t="Ranking">{!!pers.datos?.length && <select className="sel" aria-label="Periodo" value={per} onChange={e => setPer(e.target.value)}><option value="">Desde siempre</option>{pers.datos.map(x => <option key={x.id} value={x.id}>{x.nombre}</option>)}</select>}</Head><Pestanas en="ranking" />
    {p && <p className="mute sm" style={{ marginBottom: 14 }}>Del {larga(p.fecha_inicio)} al {larga(p.fecha_fin)}</p>}
    <Carga de={rk}>{l => l.length ? <><div className="podium">{alto(l[1])}{alto(l[0], 'first')}{alto(l[2])}</div>
      {l.slice(3).map(r => <div key={r.usuario_id} className={`row${r.usuario_id === yo.id ? ' rowme' : ''}`}><span className="num" style={{ width: 24, fontWeight: 700 }}>{r.posicion}</span>{ava(r)}<span className="t"><b>{r.usuario_id === yo.id ? 'Tú' : r.nombre}</b></span><b className="num">{r.puntos_totales} pts</b></div>)}</> : <Vacio>Nadie tiene puntos todavía. Se ganan completando tareas.</Vacio>}</Carga>
    {!!p?.premios.length && <><h2 style={{ margin: '20px 0 4px' }}>Premios</h2>{p.premios.map(x => <div className="row" key={x.id}><span className="disc num">{x.posicion}º</span><span className="t"><b>{x.nombre}</b><span className="mute sm">{x.nombre_usuario ?? x.descripcion}</span></span></div>)}</>}
  </section>
}
