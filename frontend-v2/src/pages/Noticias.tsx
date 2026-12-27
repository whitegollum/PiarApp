import { FormEvent, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Pencil, Plus, Send, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { corta, larga, relativa } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Comentario, Noticia } from '../lib/types'
import { useClub } from '../components/Club'
import { Campo, Formulario, nulo } from '../components/Formulario'
import { Ava, Imagen } from '../components/Pig'
import { Carga, Head, Redondo, useAccion, useUI, Vacio } from '../components/ui'
import { fotoDe } from './Canales'

const CAT: [string, string][] = [['general', 'General'], ['avisos', 'Avisos'], ['competicion', 'Competición'], ['social', 'Social'], ['mantenimiento', 'Mantenimiento']]
const cat = (n: Noticia) => CAT.find(c => c[0] === n.categoria)?.[1] ?? 'Noticia'
const Borrador = ({ n }: { n: Noticia }) => n.estado === 'publicada' ? null : <span className="tag gold">{n.estado === 'borrador' ? 'Borrador' : 'Archivada'}</span>

export default function Noticias() {
  const { ruta, base, admin } = useClub()
  const yo = useUsuario()
  const ns = useApi<Noticia[]>(`${ruta}/noticias?limit=100`)
  return <section className="card"><Head t="Noticias" volver={`${base}/mas`}>{admin && <Redondo p i={Plus} l="Crear noticia" to={`${base}/noticias/crear`} />}</Head>
    <Carga de={ns}>{todas => {
      // La API también devuelve borradores y archivadas: solo los ven su autor y los administradores
      const [a, ...l] = todas.filter(n => n.estado === 'publicada' || admin || n.autor_id === yo.id)
      if (!a) return <Vacio>Todavía no hay noticias.</Vacio>
      return <><Link className="tile wide" to={`${base}/noticias/${a.id}`} style={{ marginBottom: 16 }}><span className="pic"><Imagen src={a.imagen_url} n={a.id} /></span><b style={{ fontSize: 21 }}>{a.titulo}</b><span className="mute sm">{cat(a)} · {corta(a.fecha_creacion)}</span> <Borrador n={a} /></Link>
        <div className="list d2">{l.map(n => <Link className="item" key={n.id} to={`${base}/noticias/${n.id}`}><span className="thumb"><Imagen src={n.imagen_url} n={n.id} /></span><span className="t"><h3>{n.titulo}</h3><p>{cat(n)} · {corta(n.fecha_creacion)}{n.autor && ` · ${n.autor.nombre_completo}`}</p><Borrador n={n} /></span></Link>)}</div></>
    }}</Carga></section>
}

function Comentarios({ url }: { url: string }) {
  const { admin, socioDe } = useClub()
  const yo = useUsuario()
  const { pregunta } = useUI()
  const { hacer, ocupado } = useAccion()
  const [txt, setTxt] = useState('')
  const cs = useApi<Comentario[]>(url)
  const enviar = async (e: FormEvent) => { e.preventDefault(); if (txt.trim() && await hacer(async () => { await api.post(url, { contenido: txt.trim() }); await cs.recargar() })) setTxt('') }
  return <><h2 style={{ margin: '24px 0 8px' }}>Comentarios</h2>
    <Carga de={cs} n={1}>{l => l.length ? <>{l.map(c => <div className="row" key={c.id} style={{ alignItems: 'flex-start' }}><Ava uid={c.autor_id} socioId={fotoDe(socioDe(c.autor_id))} /><div className="t"><b>{c.autor?.nombre_completo ?? 'Socio'}</b><p className="txt pre">{c.contenido}</p><span className="mute sm">{relativa(c.fecha_creacion)}</span></div>
      {(admin || c.autor_id === yo.id) && <Redondo i={Trash2} l="Borrar comentario" on={async () => { if (await pregunta('Se borrará el comentario.', 'Borrar')) hacer(async () => { await api.del(`${url}/${c.id}`); await cs.recargar() }) }} />}</div>)}</> : <Vacio>Sé el primero en comentar.</Vacio>}</Carga>
    <form className="envia" onSubmit={enviar}><textarea aria-label="Escribe un comentario" placeholder="Escribe un comentario" rows={1} value={txt} onChange={e => setTxt(e.target.value)} /><button className="round" aria-label="Enviar comentario" disabled={ocupado || !txt.trim()}><Send size={20} /></button></form></>
}

export function NoticiaDetalle() {
  const { id } = useParams()
  const { ruta, base, admin } = useClub()
  const nav = useNavigate()
  const { pregunta } = useUI()
  const { hacer, ocupado } = useAccion()
  const url = `${ruta}/noticias/${id}`, volver = `${base}/noticias`
  const no = useApi<Noticia>(url)
  return <section className="card estrecho"><Carga de={no}>{n => <><Head t={n.titulo} volver={volver}>{admin && <Redondo i={Pencil} l="Editar noticia" to={`${volver}/${id}/editar`} />}</Head>
    <div className="hero"><Imagen src={n.imagen_url} n={n.id} /></div><p className="mute sm" style={{ marginBottom: 14 }}>{cat(n)} · {larga(n.fecha_creacion)}{n.autor && ` · ${n.autor.nombre_completo}`} <Borrador n={n} /></p>
    <p className="txt pre">{n.contenido}</p>
    {n.permite_comentarios && <Comentarios url={`${url}/comentarios`} />}
    {admin && <button type="button" className="btn r w mt" disabled={ocupado} onClick={async () => { if (await pregunta(`Se borrará «${n.titulo}» con sus comentarios. No se puede deshacer.`, 'Eliminar') && await hacer(() => api.del(url), 'Noticia eliminada')) nav(volver) }}><Trash2 size={20} />Eliminar noticia</button>}
  </>}</Carga></section>
}

export function NoticiaForm() {
  const { id } = useParams()
  const { ruta, base } = useClub()
  const nav = useNavigate()
  const no = useApi<Noticia>(id ? `${ruta}/noticias/${id}` : null)
  const volver = id ? `${base}/noticias/${id}` : `${base}/noticias`
  const campos: Campo[] = [
    { k: 'titulo', l: 'Título', req: true, largo: [5, 200] }, { k: 'categoria', l: 'Categoría', t: 'lista', o: CAT },
    { k: 'contenido', l: 'Texto', t: 'area', req: true, largo: [10, 10000], filas: 9 }, { k: 'imagen_url', l: 'Imagen', t: 'imagen' },
    { k: 'visible_para', l: 'Quién la ve', t: 'lista', o: [['socios', 'Solo socios'], ['publico', 'Todo el mundo']] },
    ...(id ? [{ k: 'estado', l: 'Estado', t: 'lista', o: [['publicada', 'Publicada'], ['borrador', 'Borrador'], ['archivada', 'Archivada']] } as Campo] : []),
    { k: 'permite_comentarios', l: 'Permitir comentarios', t: 'si' },
  ]
  return <section className="card estrecho"><Head t={id ? 'Editar noticia' : 'Crear noticia'} volver={volver} />
    {id && !no.datos ? <Carga de={no}>{() => null}</Carga> : <Formulario campos={campos} inicial={no.datos ? { ...no.datos } : { categoria: 'general', visible_para: 'socios', permite_comentarios: true }} boton={id ? 'Guardar cambios' : 'Publicar'} enviar={async v => {
      const datos = { titulo: v.titulo, contenido: v.contenido, categoria: v.categoria, visible_para: v.visible_para, permite_comentarios: !!v.permite_comentarios, imagen_url: nulo(v.imagen_url), ...(id && { estado: v.estado }) }
      const r = await (id ? api.put<Noticia>(`${ruta}/noticias/${id}`, datos) : api.post<Noticia>(`${ruta}/noticias`, datos))
      nav(`${base}/noticias/${r.id}`, { replace: true })
    }} />}</section>
}
