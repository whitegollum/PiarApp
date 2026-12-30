import { useCallback, useEffect, useLayoutEffect, useMemo, useReducer, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { TriangleAlert } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { useApi, useSondeo } from '../lib/hooks'
import type { VistaWebcam, Webcam, Webcams } from '../lib/types'
import { avisoDeFoto, desfase, haceCuanto, horaDeFoto } from '../lib/webcams'
import { Aviso, Huesos, Vacio } from './ui'

/** Qué webcams hay y cuándo llegó su última foto. La hora es la del servidor: la del móvil puede ir mal. */
export function useWebcams(ruta: string, cada: number) {
  const { datos, error, cargando, recargar } = useApi<Webcams>(`${ruta}/camaras/ultimas`)
  const ajuste = useMemo(() => datos ? desfase(datos.ahora, Date.now()) : 0, [datos])
  const [, tic] = useReducer((n: number) => n + 1, 0)
  useSondeo(recargar, cada)
  useSondeo(tic, 30000)  // el tiempo transcurrido avanza aunque no haya conexión
  return { datos, error, cargando, recargar, ahora: new Date(Date.now() + ajuste), zona: datos?.zona_horaria ?? 'Europe/Madrid' }
}

interface Archivo { url?: string; fecha?: Date; marca: number; cargando: boolean; error?: ApiError }

/** Fotos y vídeos descargados. Quedan en memoria mientras se use el componente, y se liberan al salir. */
export function useArchivos(ruta: string) {
  const [, pintar] = useReducer((n: number) => n + 1, 0)
  const todos = useRef(new Map<string, Archivo>())
  const corte = useRef<AbortController>()
  useEffect(() => {
    const c = corte.current = new AbortController(), m = todos.current
    return () => { c.abort(); m.forEach(a => a.url && URL.revokeObjectURL(a.url)); m.clear() }
  }, [ruta])

  /** `marca` es la hora que anuncia la consulta: sin una posterior a la ya descargada, no se pide nada. */
  const bajar = useCallback(async (numero: number, vista: VistaWebcam, marca = 0) => {
    const clave = `${numero}/${vista}`, antes = todos.current.get(clave), senal = corte.current?.signal
    if (!senal || senal.aborted || antes?.cargando || (antes?.url && marca <= antes.marca)) return
    todos.current.set(clave, { marca: 0, ...antes, cargando: true })
    pintar()
    let ahora: Archivo, url = ''
    try {
      const { blob, fecha } = await api.archivo(`${ruta}/camaras/${numero}/imagen?vista=${vista}`, { espera: vista === 'reciente' ? 60000 : 180000, senal })
      url = URL.createObjectURL(blob)
      if (vista === 'reciente') await decodificar(url)  // sin esto, parpadea al cambiar
      ahora = { url, fecha, marca, cargando: false }
    } catch (e) {
      ahora = { marca: 0, ...antes, cargando: false, error: e instanceof ApiError ? e : new ApiError('La imagen no se puede mostrar.', 500) }
    }
    if (senal.aborted || ahora.url !== url) URL.revokeObjectURL(url)
    if (senal.aborted) return
    if (antes?.url && antes.url !== ahora.url) { const vieja = antes.url; setTimeout(() => URL.revokeObjectURL(vieja), 1000) }
    todos.current.set(clave, ahora)
    pintar()
  }, [ruta])
  return { bajar, ver: (numero: number, vista: VistaWebcam) => todos.current.get(`${numero}/${vista}`) }
}
async function decodificar(url: string) { const i = new Image(); i.src = url; await i.decode() }

type Lista = ReturnType<typeof useWebcams>

/** La última foto, con su hora y, si hace falta, su aviso. */
export function FotoWebcam({ c, a, w, reintentar }: { c: Webcam; a?: Archivo; w: Lista; reintentar: () => void }) {
  if (!c.ultima_imagen_en && !a?.url && !w.error) return <Vacio>Esta cámara todavía no ha enviado ninguna imagen.</Vacio>
  const fallo = w.error ?? (a?.error && { texto: a.error.message, status: a.error.status })
  const aviso = avisoDeFoto({ fallo, fecha: a?.fecha, ahora: w.ahora, zona: w.zona })
  const hora = a?.fecha && horaDeFoto(a.fecha, w.zona, w.ahora)
  // La hora y el aviso, antes que la foto: en una pantalla ancha, debajo no se verían
  return <>
    {a?.fecha && <p className="mute num pie">{haceCuanto(w.ahora.getTime() - a.fecha.getTime())} · {hora}</p>}
    {aviso && <Aviso>{aviso.texto}</Aviso>}
    {a?.url ? <Ampliable key={c.numero} src={a.url} alt={`${c.nombre}, foto de ${hora}`} /> : !aviso && <Huesos n={1} />}
    {aviso?.reintentar && <button type="button" className="btn mt" onClick={reintentar}>Reintentar</button>}
  </>
}

/** Las webcams en Inicio. Sin webcams, o mientras no se sepa si las hay, no aparece nada (VIS-2, VIS-4). */
export function TarjetaWebcams({ w, ruta, base }: { w: Lista; ruta: string; base: string }) {
  const { bajar, ver } = useArchivos(ruta)
  // Con `w.datos`: si una descarga falló, se repite en la siguiente consulta aunque la hora sea la misma
  useEffect(() => w.datos?.camaras.forEach(c => { if (c.ultima_imagen_en) bajar(c.numero, 'reciente', Date.parse(c.ultima_imagen_en)) }), [bajar, w.datos])
  if (!w.datos?.camaras.length) return null
  const fotos = w.datos.camaras.map(c => ({ c, a: ver(c.numero, 'reciente') }))
  // Un fallo de la consulta es de todas: se dice una vez
  const general = w.error && avisoDeFoto({ fallo: w.error, fecha: fotos.find(f => f.a?.fecha)?.a?.fecha, ahora: w.ahora, zona: w.zona })
  return <section className="card">
    <div className="head"><h2>Webcams</h2></div>
    {general && <Aviso>{general.texto}</Aviso>}
    <div className="webcams">{fotos.map(({ c, a }) => <MiniWebcam key={c.numero} c={c} a={a} w={w} to={`${base}/webcams?camara=${c.numero}`} />)}</div>
    {(general || fotos.some(f => f.a?.error)) && <button type="button" className="btn mt" onClick={w.recargar}>Reintentar</button>}
  </section>
}
/** Una foto de la tarjeta. El enlace entero dice la cámara, la hora y el aviso, así que la foto no los repite. */
export function MiniWebcam({ c, a, w, to }: { c: Webcam; a?: Archivo; w: Pick<Lista, 'error' | 'ahora' | 'zona'>; to: string }) {
  const nunca = !c.ultima_imagen_en && !a?.url
  // Si falla la consulta, avisa la tarjeta: no se puede saber si la cámara ha dejado de enviar
  const aviso = w.error ? null : avisoDeFoto({ fallo: a?.error && { texto: a.error.message, status: a.error.status }, fecha: a?.fecha, ahora: w.ahora, zona: w.zona })
  return <Link to={to}>
    <span className={`foto${nunca || a?.url || a?.error ? '' : ' hueso'}`}>{a?.url ? <img src={a.url} alt="" /> : (nunca || a?.error) && <span className="mute sm">Sin imagen</span>}</span>
    <b>{c.nombre}</b>
    {a?.fecha && <span className="mute sm num">{haceCuanto(w.ahora.getTime() - a.fecha.getTime())} · {horaDeFoto(a.fecha, w.zona, w.ahora)}</span>}
    {nunca && <span className="mute sm">Esta cámara todavía no ha enviado ninguna imagen</span>}
    {aviso && <span className="aviso sm"><TriangleAlert size={18} /><span>{aviso.texto}</span></span>}
  </Link>
}

/** Al tocarla se ve a tamaño completo, centrada en ese punto, y se puede desplazar. */
function Ampliable({ src, alt }: { src: string; alt: string }) {
  const caja = useRef<HTMLDivElement>(null)
  const [medida, setMedida] = useState<[number, number] | null>(null)
  const [punto, setPunto] = useState<[number, number] | null>(null)
  useLayoutEffect(() => {
    const d = caja.current
    if (d && punto) d.scrollTo(d.scrollWidth * punto[0] - d.clientWidth / 2, d.scrollHeight * punto[1] - d.clientHeight / 2)
  }, [punto])
  return <div ref={caja} className="webcam" style={medida ? { aspectRatio: `${medida[0]} / ${medida[1]}` } : undefined}>
    <button type="button" aria-pressed={!!punto} aria-label={`${alt}. ${punto ? 'Reducir' : 'Ampliar'}`} style={punto && medida ? { width: `max(200%, ${medida[0]}px)`, cursor: 'zoom-out' } : undefined}
      onClick={e => {
        const r = e.currentTarget.getBoundingClientRect()
        // Con el teclado no hay punto: al centro
        setPunto(punto ? null : e.detail ? [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height] : [.5, .5])
      }}>
      <img src={src} alt="" onLoad={e => setMedida([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />
    </button>
  </div>
}
