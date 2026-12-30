import { FormEvent, useState } from 'react'
import { Camera } from 'lucide-react'
import { api } from '../lib/api'
import { useApi, useSondeo } from '../lib/hooks'
import { peso, ultimoIntento } from '../lib/recogida'
import type { CamaraRecogida, PruebaRecogida } from '../lib/types'
import { useClub } from './Club'
import { Aviso, Carga, Fila, Interruptor, useAccion, useUI } from './ui'

function Una({ c, recargar }: { c: CamaraRecogida; recargar: () => Promise<void> }) {
  const { ruta } = useClub()
  const { pregunta } = useUI()
  const { hacer, ocupado } = useAccion()
  const [url, setUrl] = useState('')
  const [cambiar, setCambiar] = useState(false)
  const [probando, setProbando] = useState(false)
  const [prueba, setPrueba] = useState<PruebaRecogida | null>(null)
  const base = `${ruta}/camaras/${c.numero}/recogida`
  const escribir = !c.tiene_url || cambiar
  const intento = ultimoIntento(c)
  const id = `recogida-${c.numero}`

  const guardar = (d: { url?: string; activa?: boolean }, hecho: string) => hacer(async () => {
    await api.put(base, d)
    setUrl(''); setCambiar(false); setPrueba(null)
    await recargar()
  }, hecho)
  const alEnviar = (e: FormEvent) => { e.preventDefault(); guardar({ url }, 'Dirección guardada') }
  const probar = async () => {
    setPrueba(null); setProbando(true)
    // La cámara tiene hasta 20 segundos para responder, y puede pedirse dos veces
    await hacer(async () => setPrueba(await api.post<PruebaRecogida>(`${base}/probar`, escribir ? { url } : {}, { espera: 45000 })))
    setProbando(false)
  }
  const quitar = async () => {
    if (await pregunta(`Se borrará la dirección de «${c.nombre}» y se dejarán de recoger sus imágenes. Las que ya hay se conservan.`, 'Quitar')) guardar({ url: '' }, 'Dirección quitada')
  }

  const botonProbar = <button type="button" className="btn o" disabled={ocupado || (escribir && !url.trim())} onClick={probar}>{probando ? 'Probando…' : 'Probar'}</button>
  return <div style={{ marginBottom: 24 }}>
    <h3 style={{ margin: '0 0 8px' }}>{c.nombre}</h3>
    {escribir ? <form onSubmit={alEnviar}>
      <div className="f g8">
        <label htmlFor={id} style={{ fontWeight: 600, fontSize: 15 }}>Dirección de la foto</label>
        <input id={id} type="text" inputMode="url" required autoComplete="off" autoCapitalize="off" spellCheck={false} maxLength={2000} placeholder="http://usuario:clave@servidor/foto.jpg" value={url} onChange={e => { setUrl(e.target.value); setPrueba(null) }} />
        <small>La que devuelve una sola imagen JPEG, no el vídeo. Se guarda cifrada y no se vuelve a enseñar.</small>
      </div>
      <div className="btns">{botonProbar}<button className="btn a" disabled={ocupado}>Guardar</button></div>
      {cambiar && <button type="button" className="btn w" style={{ marginTop: 8 }} disabled={ocupado} onClick={() => { setCambiar(false); setUrl(''); setPrueba(null) }}>Cancelar</button>}
    </form> : <>
      <Fila i={Camera} t={c.servidor ?? 'Dirección ilegible'} d={c.servidor ? 'Dirección guardada' : 'El servidor no puede descifrarla: vuelve a escribirla'} />
      <Interruptor t="Recoger una imagen por minuto" d="Mientras esté activa, no se guardan las fotos que esta cámara envíe por FTP" v={c.recogida_activa} on={v => { if (!ocupado) guardar({ activa: v }, v ? 'Recogida activada' : 'Recogida parada') }} />
      {intento && <div className="mt"><Aviso ok={intento.ok}>{intento.texto}</Aviso></div>}
      <div className="btns">{botonProbar}<button type="button" className="btn o" disabled={ocupado} onClick={() => { setCambiar(true); setPrueba(null) }}>Cambiar</button><button type="button" className="btn o" disabled={ocupado} onClick={quitar}>Quitar</button></div>
    </>}
    {prueba && <div className="mt"><Aviso ok={prueba.valida}>{prueba.valida ? `Funciona: ha llegado una imagen de ${peso(prueba.bytes ?? 0)}.` : `${prueba.motivo}.`}</Aviso></div>}
  </div>
}

/** Solo aparece si el club tiene cámaras dadas de alta. */
export function Recogida() {
  const { ruta } = useClub()
  const l = useApi<CamaraRecogida[]>(`${ruta}/camaras`)
  useSondeo(l.recargar, 30000, !!l.datos?.some(c => c.recogida_activa))
  if (l.datos && !l.datos.length) return null
  return <div className="mt">
    <h2 style={{ margin: '20px 0 4px' }}>Recogida de imágenes</h2>
    <p className="mute" style={{ marginBottom: 14 }}>Para las cámaras que no envían sus fotos: PiarApp las pide cada minuto y las archiva. No es el vídeo en directo.</p>
    <Carga de={l} n={1}>{d => <>{d.map(c => <Una key={c.numero} c={c} recargar={l.recargar} />)}</>}</Carga>
  </div>
}
