import { ReactNode, useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { CalendarDays, House, LayoutGrid, Radio, User, Wrench } from 'lucide-react'
import { Hocico } from './Pig'

const EN_MAS = ['mas', 'miembros', 'noticias', 'productos', 'documentacion', 'asistente', 'alertas', 'premios', 'editar', 'webcams']

/** Contenido más barra de navegación. Fuera de un club recuerda el último visitado. */
export function Marco({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const m = pathname.match(/^\/clubes\/(\d+)(?:\/([^/]+))?/)
  useEffect(() => { if (m) localStorage.setItem('piar_club', m[1]) }, [m?.[1]])
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  const club = m?.[1] ?? localStorage.getItem('piar_club')
  const sec = m ? m[2] ?? '' : pathname.startsWith('/perfil') ? 'perfil' : 'clubes'
  const base = `/clubes/${club}`
  const items = club ? [
    { to: base, l: 'Inicio', I: House, on: sec === '' },
    { to: `${base}/canales`, l: 'Canales', I: Radio, on: sec === 'canales' },
    { to: `${base}/eventos`, l: 'Eventos', I: CalendarDays, on: sec === 'eventos' },
    { to: `${base}/tareas`, l: 'Tareas', I: Wrench, on: sec === 'tareas' || sec === 'ranking' },
    { to: `${base}/mas`, l: 'Club', I: LayoutGrid, on: EN_MAS.includes(sec) },
    { to: '/perfil', l: 'Perfil', I: User, on: sec === 'perfil' },
  ] : [
    { to: '/', l: 'Clubes', I: House, on: sec === 'clubes' },
    { to: '/perfil', l: 'Perfil', I: User, on: sec === 'perfil' },
  ]
  return <>
    <main id="app">{children}</main>
    <nav className="nav" aria-label="Navegación principal" style={club ? undefined : { gridTemplateColumns: '1fr 1fr', maxWidth: 260 }}>
      <span className="brand"><Hocico />PiarApp</span>
      {items.map(({ to, l, I, on }) => <Link key={l} to={to} className={on ? 'on' : ''} aria-current={on ? 'page' : undefined}><I size={23} />{l}</Link>)}
    </nav>
  </>
}
