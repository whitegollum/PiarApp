import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Camara } from '../components/Camara'
import { useClub } from '../components/Club'
import { Aviso, Carga, Chips, Head, Huesos, Seg, Vacio } from '../components/ui'
import { FotoWebcam, useArchivos, useWebcams } from '../components/Webcam'
import type { VistaWebcam } from '../lib/types'
import { periodo } from '../lib/webcams'

type Vista = VistaWebcam | 'directo'
const VISTAS: [Vista, string][] = [['reciente', 'Ahora'], ['dia', 'Día'], ['mes', 'Mes'], ['anio', 'Año']]

export default function Webcams() {
  const { club, ruta, base } = useClub()
  const w = useWebcams(ruta, 60000)
  const { bajar, ver } = useArchivos(ruta)
  const [q, setQ] = useSearchParams()
  const [vista, setVista] = useState<Vista>('reciente')

  const camaras = w.datos?.camaras
  const c = camaras?.find(x => String(x.numero) === q.get('camara')) ?? camaras?.[0]
  const numero = c?.numero, ultima = c?.ultima_imagen_en
  useEffect(() => {
    if (!numero || vista === 'directo') return
    if (vista !== 'reciente') bajar(numero, vista)
    else if (ultima) bajar(numero, vista, Date.parse(ultima))
    // Con `w.datos`: si una descarga falló, se repite en la siguiente consulta aunque la hora sea la misma
  }, [bajar, numero, vista, ultima, w.datos])

  const a = c && vista !== 'directo' ? ver(c.numero, vista) : undefined
  const reintentar = () => { if (c && vista !== 'directo' && vista !== 'reciente') bajar(c.numero, vista); else w.recargar() }

  return <section className="card estrecho">
    <Head t="Webcams" volver={base} />
    <Carga de={w} n={1}>{() => !c ? <Vacio>Este club todavía no tiene webcams.</Vacio> : <>
      {camaras!.length > 1 && vista !== 'directo' && <Seg v={String(c.numero)} on={n => setQ({ camara: n }, { replace: true })} o={camaras!.map(x => [String(x.numero), x.nombre])} />}
      <Chips v={vista} on={setVista} o={club.rtsp_url ? [...VISTAS, ['directo', 'En directo']] : VISTAS} />
      {vista === 'directo' ? <Camara url={club.rtsp_url!} />
        : vista === 'reciente' ? <FotoWebcam c={c} a={a} w={w} reintentar={reintentar} />
        : a?.url && a.fecha ? <Video key={a.url} url={a.url} nombre={`${c.nombre}. ${periodo(vista, a.fecha, w.zona, w.ahora)}`} pie={periodo(vista, a.fecha, w.zona, w.ahora)} />
        : a?.error && !a.cargando ? a.error.status === 404 ? <Vacio>{a.error.message}.</Vacio> : <><Aviso>{a.error.message}</Aviso><button type="button" className="btn" onClick={reintentar}>Reintentar</button></>
        : <><p className="mute pie">Cargando el vídeo…</p><Huesos n={1} /></>}
    </>}</Carga>
  </section>
}

function Video({ url, nombre, pie }: { url: string; nombre: string; pie: string }) {
  const [error, setError] = useState(false)
  const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches
  if (error) return <Aviso>Este navegador no puede reproducir el vídeo.</Aviso>
  return <><p className="mute num pie">{pie}</p><video className="entero" src={url} aria-label={nombre} controls muted loop playsInline autoPlay={!quieto} onError={() => setError(true)} /></>
}
