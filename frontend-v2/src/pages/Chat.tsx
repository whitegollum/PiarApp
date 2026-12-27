import { FormEvent, useEffect, useRef, useState } from 'react'
import { History, Plus, Send, Trash2 } from 'lucide-react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api } from '../lib/api'
import { corta } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { MensajeChat, SesionChat } from '../lib/types'
import { useClub } from '../components/Club'
import { Carga, Head, Hoja, Redondo, useAccion, useUI, Vacio } from '../components/ui'

const IDEAS = ['¿Cuál es el próximo evento?', '¿Qué tareas hay abiertas?', '¿Quién va primero en el ranking?']

export default function Chat() {
  const { id, base } = useClub()
  const { falla } = useUI()
  const { hacer } = useAccion()
  const [ses, setSes] = useState<number | null>(null)
  const [msgs, setMsgs] = useState<Pick<MensajeChat, 'role' | 'content'>[]>([])
  const [txt, setTxt] = useState('')
  const [espera, setEspera] = useState(false)
  const [historial, setHistorial] = useState(false)
  const fin = useRef<HTMLDivElement>(null)
  useEffect(() => { if (msgs.length) fin.current?.scrollIntoView({ block: 'end', behavior: 'smooth' }) }, [msgs, espera])

  const enviar = async (t: string) => {
    if (!t.trim() || espera) return
    setTxt(''); setEspera(true); setMsgs(m => [...m, { role: 'user', content: t.trim() }])
    try {
      const r = await api.post<{ session_id: number; response: string }>('/chat/send', { message: t.trim(), session_id: ses, club_id: id }, { espera: 180000 })
      setSes(r.session_id); setMsgs(m => [...m, { role: 'assistant', content: r.response }])
    } catch (e) {
      falla(e); setMsgs(m => m.slice(0, -1)); setTxt(t) // se devuelve el texto para poder reintentar
    } finally { setEspera(false) }
  }
  return <section className="card estrecho"><Head t="Asistente" volver={`${base}/mas`}>{msgs.length > 0 && <Redondo i={Plus} l="Conversación nueva" on={() => { setSes(null); setMsgs([]) }} />}<Redondo i={History} l="Conversaciones" on={() => setHistorial(true)} /></Head>
    {!msgs.length && <><p className="mute" style={{ marginBottom: 14 }}>Pregunta por eventos, tareas, noticias o normas del club.</p><div className="list">{IDEAS.map(i => <button type="button" key={i} className="item" onClick={() => enviar(i)}>{i}</button>)}</div></>}
    <div className="list" aria-live="polite">{msgs.map((m, i) => <div key={i} className={`burb${m.role === 'user' ? ' yo' : ' md'}`}>{m.role === 'user' ? <span className="pre">{m.content}</span> : <Markdown remarkPlugins={[remarkGfm]}>{m.content}</Markdown>}</div>)}{espera && <div className="burb mute">Pensando…</div>}</div>
    <form className="envia" onSubmit={(e: FormEvent) => { e.preventDefault(); enviar(txt) }}><textarea rows={1} aria-label="Escribe tu pregunta" placeholder="Escribe tu pregunta" value={txt} onChange={e => setTxt(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); enviar(txt) } }} /><button className="round" aria-label="Enviar" disabled={espera || !txt.trim()}><Send size={20} /></button></form>
    <div ref={fin} style={{ scrollMarginBottom: 170 }} />
    {historial && <Historial cerrar={() => setHistorial(false)} abrir={s => hacer(async () => { const m = await api.get<MensajeChat[]>(`/chat/sessions/${s}/messages`); setSes(s); setMsgs(m.filter(x => x.role !== 'tool' && x.content)); setHistorial(false) })} borrada={s => { if (s === ses) { setSes(null); setMsgs([]) } }} />}
  </section>
}

function Historial({ cerrar, abrir, borrada }: { cerrar: () => void; abrir: (id: number) => void; borrada: (id: number) => void }) {
  const { id } = useClub()
  const { hacer } = useAccion()
  const ss = useApi<SesionChat[]>(`/chat/sessions?club_id=${id}`)
  return <Hoja t="Conversaciones" cerrar={cerrar}><Carga de={ss}>{l => l.length ? <>{l.map(s => <div className="row" key={s.id}><button type="button" className="t" onClick={() => abrir(s.id)}><b>{s.title ?? 'Conversación'}</b><span className="mute sm">{corta(s.updated_at)}</span></button><Redondo i={Trash2} l="Borrar conversación" on={() => hacer(async () => { await api.del(`/chat/sessions/${s.id}`); borrada(s.id); await ss.recargar() }, 'Conversación borrada')} /></div>)}</> : <Vacio>Todavía no has hablado con el asistente.</Vacio>}</Carga></Hoja>
}
