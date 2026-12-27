import { FormEvent, ReactNode, useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { api, textoError } from '../lib/api'
import { Aviso, Interruptor } from './ui'

export type Valores = Record<string, any>
export interface Campo {
  k: string; l: string
  t?: 'text' | 'email' | 'password' | 'number' | 'date' | 'time' | 'datetime-local' | 'url' | 'tel' | 'color' | 'area' | 'lista' | 'si' | 'imagen'
  req?: boolean; min?: number | string; max?: number; largo?: [number, number]; paso?: string
  ph?: string; ayuda?: string; o?: [string, string][]; auto?: string; medio?: boolean; fijo?: boolean; filas?: number
}

/** Texto vacío → null, para los campos opcionales de la API. */
export const nulo = (v: unknown) => (typeof v === 'string' && v.trim() === '' ? null : v)
export const numero = (v: unknown) => (v === '' || v === null || v === undefined ? null : Number(v))

function Entrada({ c, v, on, ocupado, setOcupado, setError }: { c: Campo; v: any; on: (v: any) => void; ocupado: boolean; setOcupado: (b: boolean) => void; setError: (e: string) => void }) {
  const [ver, setVer] = useState(false)
  const id = `c-${c.k}`
  if (c.t === 'si') return <Interruptor t={c.l} d={c.ayuda} v={!!v} on={on} />
  const comun = { id, required: c.req, placeholder: c.ph, value: v ?? '', onChange: (e: { target: { value: string } }) => on(c.t === 'email' ? e.target.value.toLowerCase() : e.target.value) }
  const subir = async (f?: File) => {
    if (!f) return
    setOcupado(true)
    try { on(await api.subirImagen(f)) } catch (e) { setError(textoError(e)) } finally { setOcupado(false) }
  }
  return (
    <div className="f g8">
      <label htmlFor={id} style={{ fontWeight: 600, fontSize: 15 }}>{c.l}{c.req ? '' : c.fijo ? '' : c.t !== 'lista' && c.t !== 'color' && <small> (opcional)</small>}</label>
      {c.t === 'area' ? <textarea {...comun} rows={c.filas ?? 4} minLength={c.largo?.[0]} maxLength={c.largo?.[1]} />
        : c.t === 'lista' ? <select {...comun}>{c.o!.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        : c.t === 'imagen' ? <>
          {v && <img className="prev" src={v} alt="Imagen elegida" />}
          <input id={id} type="file" accept="image/*" disabled={ocupado} onChange={e => subir(e.target.files?.[0])} />
          <input type="text" aria-label={`${c.l}: enlace`} placeholder="O pega un enlace" value={v ?? ''} onChange={e => on(e.target.value)} />
        </>
        : <div className="pw"><input {...comun} type={c.t === 'password' && ver ? 'text' : c.t ?? 'text'} readOnly={c.fijo} autoComplete={c.auto} min={c.min} max={c.max} step={c.paso} minLength={c.largo?.[0]} maxLength={c.largo?.[1]} inputMode={c.t === 'number' && !c.paso ? 'numeric' : undefined} />
          {c.t === 'password' && <button type="button" aria-label={ver ? 'Ocultar contraseña' : 'Mostrar contraseña'} onClick={() => setVer(!ver)}>{ver ? <EyeOff size={20} /> : <Eye size={20} />}</button>}</div>}
      {c.ayuda && <small>{c.ayuda}</small>}
    </div>
  )
}

export function Formulario({ campos, inicial = {}, boton, enviar, children }: { campos: Campo[]; inicial?: Valores; boton: string; enviar: (v: Valores) => Promise<unknown>; children?: ReactNode }) {
  const [v, setV] = useState<Valores>(inicial)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const alEnviar = async (e: FormEvent) => {
    e.preventDefault()
    setError(''); setOcupado(true)
    try { await enviar(v) } catch (err) { setError(textoError(err)) } finally { setOcupado(false) }
  }
  // Los campos marcados como "medio" se agrupan de dos en dos
  const filas: Campo[][] = []
  for (const c of campos) {
    const u = filas[filas.length - 1]
    if (c.medio && u?.length === 1 && u[0].medio) u.push(c); else filas.push([c])
  }
  const pinta = (c: Campo) => <Entrada key={c.k} c={c} v={v[c.k]} on={x => setV(p => ({ ...p, [c.k]: x }))} ocupado={ocupado} setOcupado={setOcupado} setError={setError} />
  return (
    <form onSubmit={alEnviar}>
      {filas.map(f => f.length === 2 ? <div className="two" key={f[0].k}>{f.map(pinta)}</div> : pinta(f[0]))}
      {error && <Aviso>{error}</Aviso>}
      <button className="btn a w" disabled={ocupado}>{ocupado ? 'Un momento…' : boton}</button>
      {children}
    </form>
  )
}
