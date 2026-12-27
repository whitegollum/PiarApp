import { useEffect, useRef, useState } from 'react'
import { Aviso } from './ui'

/** Vídeo en directo del campo: HLS o vídeo HTTP. Los navegadores no reproducen rtsp:// */
export function Camara({ url }: { url: string }) {
  const ref = useRef<HTMLVideoElement>(null)
  const [error, setError] = useState('')
  const esHls = /\.m3u8|hls/i.test(url), http = /^https?:/i.test(url)
  useEffect(() => {
    const v = ref.current
    if (!v || !http) return
    setError('')
    if (!esHls || v.canPlayType('application/vnd.apple.mpegurl')) { v.src = url; return () => { v.removeAttribute('src'); v.load() } }
    let fin = false, cerrar = () => {}
    import('hls.js').then(({ default: Hls }) => {
      if (fin) return
      if (!Hls.isSupported()) return setError('Este navegador no puede reproducir la cámara.')
      const h = new Hls({ lowLatencyMode: true })
      h.loadSource(url); h.attachMedia(v)
      h.on(Hls.Events.ERROR, (_, d) => { if (d.fatal) setError('La cámara no responde ahora mismo.') })
      cerrar = () => h.destroy()
    }).catch(() => setError('No se ha podido cargar el reproductor.'))
    return () => { fin = true; cerrar() }
  }, [url, esHls, http])
  if (!http) return <Aviso>La dirección de la cámara no se puede ver en el navegador. Hace falta una URL HLS (.m3u8).</Aviso>
  return <>{error && <Aviso>{error}</Aviso>}<video ref={ref} controls autoPlay muted playsInline onError={() => setError('La cámara no responde ahora mismo.')} /></>
}
