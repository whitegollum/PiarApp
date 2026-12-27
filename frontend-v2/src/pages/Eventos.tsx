import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { CalendarDays, Check, MapPin, Pencil, Plus, Trash2, Users } from 'lucide-react'
import { api } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { diaSemana, hora, larga, MESES, soloFecha, soloHora } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Asistencia, Evento } from '../lib/types'
import { useClub } from '../components/Club'
import { Campo, Formulario, nulo, numero } from '../components/Formulario'
import { Ava, Imagen } from '../components/Pig'
import { Aviso, Carga, Fila, Head, Redondo, Seg, useAccion, useUI, Vacio } from '../components/ui'
import { fotoDe } from './Canales'

const TIPOS: [string, string][] = [['social', 'Social'], ['volar_grupo', 'Vuelo en grupo'], ['competicion', 'Competición'], ['formacion', 'Formación'], ['otro', 'Otro']]
const ESTADOS: [string, string][] = [['no_iniciado', 'Programado'], ['en_curso', 'En curso'], ['finalizado', 'Finalizado'], ['cancelado', 'Cancelado']]
const etiqueta = (o: [string, string][], v?: string | null) => o.find(x => x[0] === v)?.[1]
const pasado = (e: Evento) => new Date(e.fecha_fin ?? e.fecha_inicio).getTime() < Date.now() || e.estado === 'finalizado'
const cuando = (e: Evento) => `${diaSemana(e.fecha_inicio)}, ${e.hora_inicio || hora(e.fecha_inicio)}`

function Fecha({ e }: { e: Evento }) {
  const d = new Date(e.fecha_inicio)
  return <span className="thumb" style={{ background: `var(--${pasado(e) || e.estado === 'cancelado' ? 'card' : 'acc'})` }}><span>{d.getDate()}<small>{MESES[d.getMonth()]}</small></span></span>
}
function Plazas({ e }: { e: Evento }) {
  if (!e.aforo_maximo || pasado(e)) return null
  const pc = Math.min(100, (e.inscritos_count / e.aforo_maximo) * 100), c = pc < 60 ? 'mint' : 'gold'
  return <div className="sm"><div className="foot"><span className="num">{e.inscritos_count} de {e.aforo_maximo} plazas</span><span style={{ color: `var(--${c})` }}>{pc < 60 ? 'Hay sitio' : pc < 100 ? 'Llenándose' : 'Completo'}</span></div><div className="bar"><i style={{ width: `${pc}%`, background: `var(--${c})` }} /></div></div>
}

function Apuntarse({ e, mia, hecho, ancho }: { e: Evento; mia: Asistencia | null; hecho: () => Promise<unknown>; ancho?: boolean }) {
  const { ruta } = useClub()
  const { di } = useUI()
  const { hacer, ocupado } = useAccion()
  if (pasado(e) || e.estado === 'cancelado') return null
  const dentro = mia && mia.estado !== 'cancelado', lleno = !!e.aforo_maximo && e.inscritos_count >= e.aforo_maximo
  const pulsar = () => hacer(async () => {
    const r = await api.post<Asistencia>(`${ruta}/eventos/${e.id}/asistencia`, { estado: dentro ? 'cancelado' : 'inscrito' })
    di(r.estado === 'inscrito' ? 'Te has apuntado' : r.estado === 'lista_espera' ? 'Está completo: quedas en lista de espera' : 'Ya no estás apuntado')
    await hecho()
  })
  return <button type="button" className={`btn ${dentro ? 'g' : 'a'}${ancho ? ' w' : ''}`} disabled={ocupado} onClick={pulsar} title={dentro ? 'Pulsa para borrarte' : undefined}>
    {dentro ? <><Check size={20} />{mia.estado === 'lista_espera' ? 'En espera' : 'Voy'}</> : lleno ? 'Lista de espera' : 'Me apunto'}</button>
}

function Tarjeta({ e, recargar }: { e: Evento; recargar: () => Promise<unknown> }) {
  const { ruta, base, socioDe } = useClub()
  const yo = useUsuario()
  const as = useApi<Asistencia[]>(`${ruta}/eventos/${e.id}/asistencia`)
  const van = as.datos?.filter(a => a.estado === 'inscrito') ?? []
  return <article className="ev">
    <Link className="h" to={`${base}/eventos/${e.id}`}><Fecha e={e} /><span className="t"><h3>{e.nombre}</h3><p className="mute sm">{cuando(e)}</p>{e.ubicacion && <p className="mute sm">{e.ubicacion}</p>}{e.estado === 'cancelado' && <span className="tag redb">Cancelado</span>}</span></Link>
    <Plazas e={e} />
    <div className="foot"><span className="faces">{van.slice(0, 3).map(a => <Ava key={a.id} uid={a.usuario_id} socioId={fotoDe(socioDe(a.usuario_id))} />)}<span>{e.inscritos_count} {pasado(e) ? 'asistieron' : e.inscritos_count === 1 ? 'apuntado' : 'apuntados'}</span></span>
      {as.datos && <Apuntarse e={e} mia={as.datos.find(a => a.usuario_id === yo.id) ?? null} hecho={() => Promise.all([as.recargar(), recargar()])} />}</div>
  </article>
}

export default function Eventos() {
  const { ruta, base, admin } = useClub()
  const [tab, setTab] = useState<'prox' | 'ant'>('prox')
  const evs = useApi<Evento[]>(`${ruta}/eventos?limit=100`)
  return <section className="card"><Head t="Eventos">{admin && <Redondo p i={Plus} l="Crear evento" to={`${base}/eventos/crear`} />}</Head>
    <Seg v={tab} on={setTab} o={[['prox', 'Próximos'], ['ant', 'Anteriores']]} />
    <Carga de={evs}>{l => {
      const v = l.filter(e => pasado(e) === (tab === 'ant')).sort((a, b) => (tab === 'ant' ? -1 : 1) * a.fecha_inicio.localeCompare(b.fecha_inicio))
      return v.length ? <div className="list d2" style={{ gap: 12 }}>{v.map(e => <Tarjeta key={e.id} e={e} recargar={evs.recargar} />)}</div> : <Vacio>{tab === 'prox' ? 'No hay eventos a la vista.' : 'Todavía no hay eventos pasados.'}</Vacio>
    }}</Carga></section>
}

export function EventoDetalle() {
  const { id } = useParams()
  const { ruta, base, admin, socioDe } = useClub()
  const yo = useUsuario(), nav = useNavigate()
  const { pregunta } = useUI()
  const { hacer, ocupado } = useAccion()
  const ev = useApi<Evento>(`${ruta}/eventos/${id}`)
  const as = useApi<Asistencia[]>(`${ruta}/eventos/${id}/asistencia`)
  const volver = `${base}/eventos`
  return <section className="card estrecho"><Carga de={ev}>{x => {
    const van = as.datos?.filter(a => a.estado === 'inscrito') ?? [], espera = as.datos?.filter(a => a.estado === 'lista_espera') ?? []
    // El detalle no trae el recuento, así que se cuenta desde la lista de asistentes
    const e = { ...x, inscritos_count: as.datos ? van.length : x.inscritos_count }
    const tipo = !['social', 'otro'].includes(e.tipo ?? 'otro') && etiqueta(TIPOS, e.tipo)
    return <><Head t={e.nombre} volver={volver}>{admin && <Redondo i={Pencil} l="Editar evento" to={`${volver}/${id}/editar`} />}</Head>
      {e.estado === 'cancelado' && <Aviso>Este evento se ha cancelado.</Aviso>}
      {e.imagen_url && <div className="hero"><Imagen src={e.imagen_url} n={e.id} /></div>}
      {tipo && <span className="tag">{tipo}</span>}
      <Fila i={CalendarDays} t={cuando(e)} d={`${larga(e.fecha_inicio)}${e.fecha_fin ? `, hasta ${soloFecha(e.fecha_fin) === soloFecha(e.fecha_inicio) ? '' : `${larga(e.fecha_fin)}, `}${hora(e.fecha_fin)}` : ''}`} />
      {e.ubicacion && <Fila i={MapPin} t={e.ubicacion} />}
      <p className="txt pre" style={{ margin: '10px 0 16px' }}>{e.descripcion}</p>
      {e.requisitos?.notas && <><h2>Qué necesitas</h2><p className="txt pre mute" style={{ margin: '6px 0 16px' }}>{e.requisitos.notas}</p></>}
      <div className="g14"><Plazas e={e} />{as.datos && <Apuntarse ancho e={e} mia={as.datos.find(a => a.usuario_id === yo.id) ?? null} hecho={as.recargar} />}</div>
      <h2 style={{ margin: '22px 0 6px' }}>{pasado(e) ? 'Asistieron' : 'Van'} {van.length}</h2>
      {[...van, ...espera].map(a => <div className="row" key={a.id}><Ava uid={a.usuario_id} socioId={fotoDe(socioDe(a.usuario_id))} /><span className="t"><b>{a.usuario_id === yo.id ? 'Tú' : a.usuario?.nombre_completo ?? 'Socio'}</b></span>{a.estado === 'lista_espera' && <span className="tag gold">En espera</span>}</div>)}
      {as.datos && !van.length && <Fila i={Users} t="Nadie se ha apuntado todavía" />}
      {admin && <button type="button" className="btn r w mt" disabled={ocupado} onClick={async () => { if (await pregunta(`Se borrará «${e.nombre}» con su lista de asistentes. No se puede deshacer.`, 'Eliminar') && await hacer(() => api.del(`${ruta}/eventos/${id}`), 'Evento eliminado')) nav(volver) }}><Trash2 size={20} />Eliminar evento</button>}
    </>
  }}</Carga></section>
}

export function EventoForm() {
  const { id } = useParams()
  const { ruta, base } = useClub()
  const nav = useNavigate()
  const ev = useApi<Evento>(id ? `${ruta}/eventos/${id}` : null)
  const volver = id ? `${base}/eventos/${id}` : `${base}/eventos`
  const campos: Campo[] = [
    { k: 'nombre', l: 'Nombre', req: true, largo: [5, 200], ph: 'Quedada de fin de semana' },
    { k: 'fecha', l: 'Día', t: 'date', req: true, medio: true }, { k: 'hora', l: 'Hora', t: 'time', req: true, medio: true },
    { k: 'fechaFin', l: 'Termina', t: 'date', medio: true }, { k: 'horaFin', l: 'Hora', t: 'time', medio: true },
    { k: 'ubicacion', l: 'Lugar' }, { k: 'aforo_maximo', l: 'Plazas', t: 'number', min: 1, ayuda: 'Vacío si no hay límite' },
    { k: 'tipo', l: 'Tipo', t: 'lista', o: TIPOS },
    { k: 'descripcion', l: 'Descripción', t: 'area', req: true, largo: [10, 10000], filas: 5 },
    { k: 'notas', l: 'Qué hace falta llevar', t: 'area', filas: 2 }, { k: 'imagen_url', l: 'Imagen', t: 'imagen' },
    ...(id ? [{ k: 'estado', l: 'Estado', t: 'lista', o: ESTADOS } as Campo] : []),
  ]
  const e = ev.datos
  if (id && !e) return <section className="card estrecho"><Head t="Editar evento" volver={volver} /><Carga de={ev}>{() => null}</Carga></section>
  const inicial = e ? { ...e, notas: e.requisitos?.notas, fecha: soloFecha(e.fecha_inicio), hora: soloHora(e.fecha_inicio), fechaFin: soloFecha(e.fecha_fin), horaFin: soloHora(e.fecha_fin) } : { tipo: 'social', hora: '10:00' }
  return <section className="card estrecho"><Head t={id ? 'Editar evento' : 'Crear evento'} volver={volver} />
    <Formulario campos={campos} inicial={inicial} boton={id ? 'Guardar cambios' : 'Crear evento'} enviar={async v => {
      const fecha_inicio = `${v.fecha}T${v.hora}:00`
      const fecha_fin = v.fechaFin || v.horaFin ? `${v.fechaFin || v.fecha}T${v.horaFin || v.hora}:00` : null
      if (fecha_fin && fecha_fin <= fecha_inicio) throw new Error('El final tiene que ser posterior al inicio.')
      const datos = {
        nombre: v.nombre, descripcion: v.descripcion, tipo: v.tipo, fecha_inicio, fecha_fin, hora_inicio: v.hora, hora_fin: nulo(v.horaFin), ubicacion: nulo(v.ubicacion),
        aforo_maximo: numero(v.aforo_maximo), requisitos: v.notas?.trim() ? { notas: v.notas.trim() } : null, imagen_url: nulo(v.imagen_url), ...(id && { estado: v.estado }),
      }
      const r = await (id ? api.put<Evento>(`${ruta}/eventos/${id}`, datos) : api.post<Evento>(`${ruta}/eventos`, datos))
      nav(`${base}/eventos/${r.id}`, { replace: true })
    }} /></section>
}
