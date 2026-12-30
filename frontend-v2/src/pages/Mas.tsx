import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BellRing, FileText, Gift, LucideIcon, MessageCircle, Newspaper, Search, Settings, ShoppingBag, Trophy, Users, Webcam } from 'lucide-react'
import { useClub } from '../components/Club'
import { Chips, Head, Vacio } from '../components/ui'
import { useApi } from '../lib/hooks'
import type { Webcams } from '../lib/types'

type Grupo = 'Club' | 'Tuyo' | 'Gestión'
const SITIOS: [string, LucideIcon, string, string, string, Grupo][] = [
  ['noticias', Newspaper, '#ff9ccb', 'Noticias', 'Avisos y crónicas del campo.', 'Club'],
  ['webcams', Webcam, '#ff8f6b', 'Webcams', 'Cómo está el campo ahora, y cómo ha ido el día.', 'Club'],
  ['miembros', Users, '#58c7ff', 'Socios', 'Quién forma parte del club.', 'Club'],
  ['productos', ShoppingBag, '#ffd34d', 'Tienda', 'Material recomendado por el club.', 'Club'],
  ['documentacion', FileText, '#7ce3b4', 'Documentos', 'Tu seguro RC y número de operador.', 'Tuyo'],
  ['ranking', Trophy, '#b9a4ff', 'Ranking', 'Puntos por tareas comunitarias.', 'Club'],
  ['asistente', MessageCircle, '#ffffff', 'Asistente', 'Pregunta lo que quieras sobre el club.', 'Tuyo'],
  ['alertas', BellRing, '#ffb03a', 'Alertas', 'Documentos que faltan o caducan.', 'Gestión'],
  ['premios', Gift, '#ff8a5c', 'Premios', 'Periodos y ganadores.', 'Gestión'],
  ['editar', Settings, '#d94f5c', 'Configuración', 'Datos, código de acceso y cámara.', 'Gestión'],
]
const llano = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

export default function Mas() {
  const { club, base, ruta, admin } = useClub()
  const hayWebcams = !!useApi<Webcams>(`${ruta}/camaras/ultimas`).datos?.camaras.length
  const [q, setQ] = useState('')
  const [g, setG] = useState<'Todo' | Grupo>('Todo')
  const mios = SITIOS.filter(s => (admin || s[5] !== 'Gestión') && (hayWebcams || s[0] !== 'webcams'))
  const l = mios.filter(s => (g === 'Todo' || s[5] === g) && llano(s[3] + s[4]).includes(llano(q.trim())))
  return <><label className="search" style={{ background: 'var(--card)' }}><Search size={20} /><input type="search" placeholder="Buscar en el club" aria-label="Buscar en el club" value={q} onChange={e => setQ(e.target.value)} /></label>
    <section className="card"><Head t={club.nombre} /><Chips v={g} on={setG} o={(['Todo', 'Club', 'Tuyo', ...(admin ? ['Gestión'] : [])] as ('Todo' | Grupo)[]).map(x => [x, x])} />
      <div className="list d2">{l.map(([r, I, c, t, d]) => <Link className="item" key={r} to={`${base}/${r}`}><span className="thumb" style={{ background: c, color: '#1b1230' }}><I size={34} /></span><span className="t"><h3>{t}</h3><p>{d}</p></span></Link>)}</div>
      {!l.length && <Vacio>No hay nada con ese nombre.</Vacio>}</section></>
}
