import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Check, ChevronRight, LucideIcon, TriangleAlert, X } from 'lucide-react'
import { textoError } from '../lib/api'

export function Head({ t, children, volver }: { t: ReactNode; children?: ReactNode; volver?: string }) {
  return (
    <div className="head">
      {volver && <Link to={volver} className="round" style={{ flex: 'none' }} aria-label="Volver"><ArrowLeft size={20} /></Link>}
      <h1 style={{ flex: 1 }}>{t}</h1>{children}
    </div>
  )
}
export function Redondo({ i: I, l, on, to, p, gira }: { i: LucideIcon; l: string; on?: () => void; to?: string; p?: boolean; gira?: boolean }) {
  const c = `round${p ? ' p' : ''}`, icono = <I size={20} className={gira ? 'gira' : ''} />
  return to ? <Link to={to} className={c} aria-label={l} title={l}>{icono}</Link> : <button type="button" className={c} aria-label={l} title={l} onClick={on}>{icono}</button>
}
export function Seg<T extends string>({ v, on, o }: { v: T; on: (v: T) => void; o: [T, string][] }) {
  return <div className="seg">{o.map(([k, l]) => <button key={k} type="button" aria-pressed={v === k} className={v === k ? 'on' : ''} onClick={() => on(k)}>{l}</button>)}</div>
}
export function Chips<T extends string>({ v, on, o, sin }: { v: T | null; on: (v: T) => void; o: [T, string][]; sin?: (v: T) => boolean }) {
  return <div className="chips">{o.map(([k, l]) => <button key={k} type="button" aria-pressed={v === k} className={`chip${v === k ? ' on' : ''}`} disabled={sin?.(k)} onClick={() => on(k)}>{l}</button>)}</div>
}
export function Fila({ i: I, t, d, to, on, fin }: { i: LucideIcon; t: ReactNode; d?: ReactNode; to?: string; on?: () => void; fin?: ReactNode }) {
  const c = <><span className="sq"><I size={20} /></span><span className="t"><b>{t}</b>{d && <span className="mute sm">{d}</span>}</span>{fin}</>
  return to ? <Link className="row" to={to}>{c}</Link> : on ? <button type="button" className="row" onClick={on}>{c}</button> : <div className="row">{c}</div>
}
export function Opcion({ i: I, t, v, to, on, href }: { i: LucideIcon; t: string; v?: string; to?: string; on?: () => void; href?: string }) {
  const c = <><I size={20} /><span>{t}</span>{v && <span className="mute sm">{v}</span>}<ChevronRight size={20} /></>
  if (href) return <a className="set" href={href}>{c}</a>
  return to ? <Link className="set" to={to}>{c}</Link> : <button type="button" className="set" onClick={on}>{c}</button>
}
export function Interruptor({ t, d, v, on, i: I }: { t: string; d?: string; v: boolean; on: (v: boolean) => void; i?: LucideIcon }) {
  return (
    <button type="button" className="set" role="switch" aria-checked={v} onClick={() => on(!v)}>
      {I ? <I size={20} /> : <span />}<span>{t}{d && <span className="mute sm" style={{ display: 'block', fontWeight: 500 }}>{d}</span>}</span><span className="sw" />
    </button>
  )
}
export const Aviso = ({ children, ok }: { children: ReactNode; ok?: boolean }) =>
  <div className={`alerta${ok ? ' ok' : ''}`} role={ok ? 'status' : 'alert'}>{ok ? <Check size={20} /> : <TriangleAlert size={20} />}<span>{children}</span></div>
export const Huesos = ({ n = 3 }: { n?: number }) => <div className="list" role="status" aria-label="Cargando">{Array.from({ length: n }, (_, i) => <div key={i} className="hueso" />)}</div>
export const Vacio = ({ children }: { children: ReactNode }) => <p className="empty">{children}</p>

/** Resuelve los tres estados de una carga: error, espera y datos. */
export function Carga<T>({ de, children, n }: { de: { datos: T | null; error: { texto: string } | null; recargar: () => void }; children: (d: T) => ReactNode; n?: number }) {
  if (de.datos) return <>{children(de.datos)}</>
  if (de.error) return <div><Aviso>{de.error.texto}</Aviso><button type="button" className="btn" onClick={de.recargar}>Reintentar</button></div>
  return <Huesos n={n} />
}

export function Hoja({ t, cerrar, children }: { t: ReactNode; cerrar: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); return () => d?.close() }, [])
  return (
    <dialog ref={ref} onCancel={e => { e.preventDefault(); cerrar() }} onClick={e => { if (e.target === ref.current) cerrar() }}>
      <div className="head"><h2>{t}</h2><button type="button" className="round" aria-label="Cerrar" onClick={cerrar}><X size={20} /></button></div>
      {children}
    </dialog>
  )
}

/* ---------- Avisos breves y confirmaciones ---------- */
interface UI { di: (t: string) => void; falla: (e: unknown) => void; pregunta: (texto: string, boton: string) => Promise<boolean> }
const Ctx = createContext<UI | null>(null)
export function UIProvider({ children }: { children: ReactNode }) {
  const [msg, setMsg] = useState('')
  const [visible, setVisible] = useState(false)
  const [duda, setDuda] = useState<{ texto: string; boton: string; fin: (v: boolean) => void } | null>(null)
  const reloj = useRef<ReturnType<typeof setTimeout>>()
  const caja = useRef<HTMLDivElement>(null)
  // Como popover, el aviso queda por encima de las hojas modales abiertas
  useEffect(() => {
    const d = caja.current
    if (!d?.showPopover) return
    d.setAttribute('popover', 'manual')
    if (visible) { d.hidePopover(); d.showPopover() }
  }, [visible, msg])
  const di = useCallback((t: string) => {
    setMsg(t); setVisible(true); clearTimeout(reloj.current)
    reloj.current = setTimeout(() => setVisible(false), Math.max(2600, t.length * 60))
  }, [])
  const falla = useCallback((e: unknown) => di(textoError(e)), [di])
  const pregunta = useCallback((texto: string, boton: string) => new Promise<boolean>(fin => setDuda({ texto, boton, fin })), [])
  const [valor] = useState(() => ({ di, falla, pregunta }))
  const cierra = (v: boolean) => { duda?.fin(v); setDuda(null) }
  return (
    <Ctx.Provider value={valor}>
      {children}
      {duda && <Hoja t="¿Seguro?" cerrar={() => cierra(false)}><p style={{ marginBottom: 18 }}>{duda.texto}</p><div className="btns"><button type="button" className="btn o" onClick={() => cierra(false)}>Cancelar</button><button type="button" className="btn a" onClick={() => cierra(true)}>{duda.boton}</button></div></Hoja>}
      <div ref={caja} className={`toast${visible ? ' on' : ''}`} role="status">{msg}</div>
    </Ctx.Provider>
  )
}
export function useUI() { const c = useContext(Ctx); if (!c) throw new Error('useUI necesita UIProvider'); return c }
/** Ejecuta una acción, avisa del resultado y evita dobles pulsaciones. */
export function useAccion() {
  const { di, falla } = useUI()
  const [ocupado, setOcupado] = useState(false)
  const hacer = useCallback(async (fn: () => Promise<unknown>, hecho?: string) => {
    setOcupado(true)
    try { await fn(); if (hecho) di(hecho); return true } catch (e) { falla(e); return false } finally { setOcupado(false) }
  }, [di, falla])
  return { hacer, ocupado }
}
