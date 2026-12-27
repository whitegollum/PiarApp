import { useEffect, useState } from 'react'
import { api } from '../lib/api'

const FONDOS = ['#ffd34d', '#58c7ff', '#ffffff', '#ff9ccb', '#7ce3b4', '#ff8a5c', '#b9a4ff', '#d94f5c']
const ROPAS = ['#4c38d6', '#1b1230', '#e23b5a', '#1c8a6a', '#f07c1f']
const T = '#1b1230'

const Ojos = () => <>
  <circle cx="38" cy="50" r="5.5" fill="#fff" /><circle cx="62" cy="50" r="5.5" fill="#fff" />
  <circle cx="39" cy="51" r="3" fill={T} /><circle cx="61" cy="51" r="3" fill={T} />
</>
const COMPLEMENTOS = [
  <><path d="M22 46h56" stroke={T} strokeWidth="6" /><rect x="27" y="38" width="46" height="21" rx="7" fill={T} /><rect x="32" y="43" width="36" height="9" rx="4" fill="#58e0ff" /><path d="M36 38v-9M64 38v-9" stroke={T} strokeWidth="3" /><circle cx="36" cy="28" r="3" fill="#e23b5a" /><circle cx="64" cy="28" r="3" fill="#e23b5a" /></>,
  <><Ojos /><path d="M24 41q26-38 52 0z" fill="#e23b5a" /><path d="M50 41h36q-6-9-20-8z" fill="#a81f3d" /></>,
  <><path d="M23 48q0-28 27-28t27 28l-5-3q-22-8-44 0z" fill="#7a4a26" /><circle cx="38" cy="49" r="10" fill="#caa25a" /><circle cx="62" cy="49" r="10" fill="#caa25a" /><circle cx="38" cy="49" r="7" fill="#bdeaff" /><circle cx="62" cy="49" r="7" fill="#bdeaff" /><circle cx="39" cy="50" r="3" fill={T} /><circle cx="61" cy="50" r="3" fill={T} /></>,
  <><Ojos /><path d="M22 52q0-34 28-34t28 34" fill="none" stroke={T} strokeWidth="5" /><rect x="16" y="45" width="11" height="19" rx="5" fill="#4c38d6" /><rect x="73" y="45" width="11" height="19" rx="5" fill="#4c38d6" /></>,
  <><path d="M26 44h48l-3 11q-9 7-17-2l-2-3h-4l-2 3q-8 9-17 2z" fill={T} /><path d="M32 47h7l-4 6zM56 47h7l-4 6z" fill="#fff" opacity=".45" /></>,
  <><path d="M24 47h52v11q-13 5-23-3h-6q-10 8-23 3z" fill="#fff" /><path d="M28 49h18v6q-9 3-18 0z" fill="#2f7bff" /><path d="M54 49h18v6q-9 3-18 0z" fill="#ff3b4e" /></>,
]

/** Cerdo piloto: el mismo número da siempre el mismo dibujo. */
export function Pig({ n }: { n: number }) {
  const fondo = FONDOS[n % 8]
  const piel = fondo === '#ff9ccb' ? '#f7b7a3' : ['#ff9fc0', '#f7b7a3', '#ff86b0', '#e8a0c8'][n % 4]
  return (
    <svg viewBox="0 0 100 100" aria-hidden="true">
      <rect width="100" height="100" fill={fondo} />
      <path d="M12 104q2-26 38-26t38 26z" fill={ROPAS[n % 5]} />
      <path d="M27 38 20 14q17 0 25 14zM73 38l7-24q-17 0-25 14z" fill={piel} />
      <path d="M28 30l-3-11q9 2 13 9zM72 30l3-11q-9 2-13 9z" fill="#d8557f" />
      <ellipse cx="50" cy="54" rx="30" ry="29" fill={piel} />
      <path d="M50 83c17 0 30-13 30-29q0-7-3-13 0 32-41 38 6 4 14 4z" fill="#a32a5c" opacity=".2" />
      {COMPLEMENTOS[n % 6]}
      <ellipse cx="50" cy="66" rx="14" ry="10" fill="#e8568c" />
      <ellipse cx="45" cy="66" rx="2.6" ry="4" fill={T} /><ellipse cx="55" cy="66" rx="2.6" ry="4" fill={T} />
      <path d="M42 79q8 4 16-1" stroke={T} strokeWidth="2.5" fill="none" strokeLinecap="round" />
    </svg>
  )
}

const fotos = new Map<number, Promise<string | null>>()
/** Tras subir una foto nueva hay que olvidar la anterior. */
export const olvidarFoto = (socioId: number) => { fotos.delete(socioId) }

function useFoto(socioId?: number) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    setUrl(null)
    if (!socioId) return
    let vivo = true
    if (!fotos.has(socioId)) fotos.set(socioId, api.blob(`/socios/${socioId}/foto`).then(b => URL.createObjectURL(b)).catch(() => null))
    fotos.get(socioId)!.then(u => { if (vivo) setUrl(u) })
    return () => { vivo = false }
  }, [socioId])
  return url
}

/** Foto de carnet si existe; si no, el cerdo piloto. */
export function Retrato({ uid, socioId }: { uid: number; socioId?: number }) {
  const url = useFoto(socioId)
  return url ? <img src={url} alt="" /> : <Pig n={uid} />
}
export const Ava = (p: { uid: number; socioId?: number }) => <span className="ava"><Retrato {...p} /></span>

export const Hocico = () => (
  <svg viewBox="0 0 40 28" aria-hidden="true">
    <rect x="1" y="1" width="38" height="26" rx="13" fill="#ec2d74" />
    <ellipse cx="14" cy="14" rx="4" ry="6" fill="#1b0b14" /><ellipse cx="26" cy="14" rx="4" ry="6" fill="#1b0b14" />
    <path d="M9 6q11-5 22 0" stroke="#ff9cc3" strokeWidth="2" fill="none" strokeLinecap="round" />
  </svg>
)

const CIELOS = [['#3f7bff', '#ffc4a3', '#2f7d56'], ['#5b2bd1', '#ff8fb4', '#241a5e'], ['#ff7a59', '#ffe08a', '#7a3a56'], ['#2f7bff', '#bfe6ff', '#3c8c5a']]
/** Ilustración para noticias sin imagen. */
export function Escena({ n }: { n: number }) {
  const [a, b, c] = CIELOS[n % 4]
  const id = `cielo${n % 4}`
  return (
    <svg viewBox="0 0 160 90" width="100%" height="100%" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs><linearGradient id={id} x2="0" y2="1"><stop stopColor={a} /><stop offset="1" stopColor={b} /></linearGradient></defs>
      <rect width="160" height="90" fill={`url(#${id})`} /><circle cx="126" cy="26" r="11" fill="#fff3c4" />
      <path d="M0 62q28-20 56-6t52-4 52 2v36H0z" fill={c} opacity=".55" /><path d="M0 72q50-12 100-4t60-3v25H0z" fill={c} />
      <g transform="translate(62 34) rotate(-12)"><path d="M-22 0q22-7 46 0-6 6-24 6T-22 0z" fill="#fff" /><path d="M-4 1l-9 15h8L10 2z" fill="#ec2d74" /><path d="M-22 0l-7-10h7l8 8z" fill="#ec2d74" /><path d="M25-8v16" stroke={T} strokeWidth="2" /></g>
    </svg>
  )
}
/** Imagen subida; si falla o no hay, la ilustración. */
export function Imagen({ src, n, alt = '' }: { src?: string | null; n: number; alt?: string }) {
  const [rota, setRota] = useState(false)
  return src && !rota ? <img src={src} alt={alt} loading="lazy" onError={() => setRota(true)} /> : <Escena n={n} />
}
