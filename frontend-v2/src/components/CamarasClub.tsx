import { FormEvent, useMemo, useState } from 'react'
import { Camera, Pencil } from 'lucide-react'
import { api, textoError } from '../lib/api'
import { useUsuario } from '../lib/auth'
import { alCambiar, fotos, ORIGENES, peso, ultimaFoto, ultimoIntento } from '../lib/camaras'
import { useApi, useSondeo } from '../lib/hooks'
import type { CamaraConfig, CamaraLibre, CamarasConfig, Origen, PruebaRecogida } from '../lib/types'
import { desfase } from '../lib/webcams'
import { AyudaFtp } from './AyudaFtp'
import { useClub } from './Club'
import { Aviso, Carga, Fila, Hoja, Redondo, Seg, useUI } from './ui'

const NOMBRE_ORIGEN = Object.fromEntries(ORIGENES) as Record<Origen, string>
type Cambio = { nombre?: string; origen?: Origen; url?: string }

function CampoNombre({ id, v, on }: { id: string; v: string; on: (v: string) => void }) {
  return <div className="f g8"><label htmlFor={id} style={{ fontWeight: 600, fontSize: 15 }}>Nombre</label>
    <input id={id} type="text" required maxLength={100} autoComplete="off" value={v} onChange={e => on(e.target.value)} /></div>
}
function CampoUrl({ id, v, on }: { id: string; v: string; on: (v: string) => void }) {
  return <div className="f g8"><label htmlFor={id} style={{ fontWeight: 600, fontSize: 15 }}>Dirección de la foto</label>
    <input id={id} type="text" inputMode="url" required autoComplete="off" autoCapitalize="off" spellCheck={false} maxLength={2000} placeholder="http://usuario:clave@servidor/foto.jpg" value={v} onChange={e => on(e.target.value)} />
    <small>La que devuelve una sola imagen JPEG, no el vídeo. Se guarda cifrada y no se vuelve a enseñar.</small></div>
}

function Una({ c, l, ahora, jefe, recargar }: { c: CamaraConfig; l: CamarasConfig; ahora: Date; jefe: boolean; recargar: () => Promise<void> }) {
  const { ruta } = useClub()
  const { di, pregunta } = useUI()
  // Qué se está escribiendo: el nombre, otra dirección, o la primera para pasar a HTTP
  const [editando, setEditando] = useState<'nombre' | 'url' | 'http' | null>(null)
  const [texto, setTexto] = useState('')
  const [error, setError] = useState('')
  const [espera, setEspera] = useState<'guardar' | 'probar' | null>(null)
  const [prueba, setPrueba] = useState<PruebaRecogida | null>(null)
  const [ayuda, setAyuda] = useState(false)
  const base = `${ruta}/camaras/${c.numero}`
  const foto = ultimaFoto(c, ahora, l.zona_horaria)
  const intento = ultimoIntento(c, ahora, l.zona_horaria)
  const escribeUrl = editando === 'url' || editando === 'http'

  const abrir = (que: typeof editando) => { setEditando(que); setTexto(que === 'nombre' ? c.nombre : ''); setError(''); setPrueba(null) }
  const guardar = async (d: Cambio, hecho: string) => {
    setEspera('guardar'); setError('')
    try { await api.put(base, d); abrir(null); di(hecho) } catch (e) { setError(textoError(e)) }
    // También si falla: puede haberla cambiado otra persona
    await recargar()
    setEspera(null)
  }
  const elegir = async (o: Origen) => {
    if (espera) return
    if (o === c.origen) { if (editando === 'http') abrir(null); return }
    if (o === 'http' && !c.tiene_url) { if (editando !== 'http') abrir('http'); return }
    abrir(null)
    if (await pregunta(alCambiar(c.origen, o), o === 'desactivada' ? 'Desactivar' : `Usar ${NOMBRE_ORIGEN[o]}`))
      await guardar({ origen: o }, o === 'desactivada' ? 'Cámara desactivada' : `Origen cambiado a ${NOMBRE_ORIGEN[o]}`)
  }
  const probar = async () => {
    setPrueba(null); setError(''); setEspera('probar')
    // La cámara tiene hasta 20 segundos para responder, y puede pedirse dos veces
    try { setPrueba(await api.post<PruebaRecogida>(`${base}/recogida/probar`, escribeUrl ? { url: texto } : {}, { espera: 45000 })) } catch (e) { setError(textoError(e)) }
    setEspera(null)
  }
  const quitar = async () => {
    if (await pregunta(`Se borrará la dirección de «${c.nombre}». Para volver a usar HTTP habrá que escribirla otra vez.`, 'Quitar')) guardar({ url: '' }, 'Dirección quitada')
  }
  const alEnviar = (e: FormEvent) => {
    e.preventDefault()
    if (editando === 'nombre') guardar({ nombre: texto }, 'Nombre cambiado')
    else guardar(editando === 'http' ? { url: texto, origen: 'http' } : { url: texto }, editando === 'http' ? 'Origen cambiado a HTTP' : 'Dirección guardada')
  }
  const botonProbar = <button type="button" className="btn o" disabled={!!espera || (escribeUrl && !texto.trim())} onClick={probar}>{espera === 'probar' ? 'Probando…' : 'Probar'}</button>
  const cancelar = <button type="button" className="btn w" style={{ marginTop: 8 }} disabled={!!espera} onClick={() => abrir(null)}>Cancelar</button>

  return <div style={{ marginBottom: 28 }}>
    {editando === 'nombre' ? <form onSubmit={alEnviar}><CampoNombre id={`nombre-${c.numero}`} v={texto} on={setTexto} /><button className="btn a w" disabled={!!espera}>Guardar nombre</button>{cancelar}<div className="mt" /></form>
      : <div className="head" style={{ marginBottom: 8 }}><div style={{ flex: 1 }}><h3 style={{ margin: 0, overflowWrap: 'anywhere' }}>{c.nombre} <span className="mute sm">Cámara {c.numero}</span></h3>{!foto.aviso && <p className="mute sm num">{foto.texto}</p>}</div><Redondo i={Pencil} l={`Cambiar el nombre de ${c.nombre}`} on={() => abrir('nombre')} /></div>}
    {foto.aviso && <Aviso>{foto.texto}</Aviso>}
    <div className="origen" role="group" aria-label={`Origen de las fotos de ${c.nombre}`}><Seg v={editando === 'http' ? 'http' : c.origen} on={elegir} o={ORIGENES} /></div>

    {escribeUrl ? <form onSubmit={alEnviar}>
      {editando === 'http' && <p className="mute" style={{ marginBottom: 14 }}>{c.origen === 'desactivada' ? 'Sigue desactivada' : `Sigue en ${NOMBRE_ORIGEN[c.origen]}`} hasta que guardes la dirección. Al guardarla, {alCambiar(c.origen, 'http')}</p>}
      <CampoUrl id={`url-${c.numero}`} v={texto} on={v => { setTexto(v); setPrueba(null) }} />
      <div className={editando === 'http' ? 'g8' : 'btns'}>{botonProbar}<button className="btn a" disabled={!!espera}>{editando === 'http' ? 'Guardar y usar HTTP' : 'Guardar'}</button></div>
      {cancelar}
    </form> : c.origen === 'http' ? <>
      <Fila i={Camera} t={c.servidor ?? 'Dirección ilegible'} d={c.servidor ? 'PiarApp le pide una foto por minuto' : 'El servidor no puede descifrarla: vuelve a escribirla'} />
      {intento && <div className="mt"><Aviso ok={intento.ok}>{intento.texto}</Aviso></div>}
      <div className="btns">{botonProbar}<button type="button" className="btn o" disabled={!!espera} onClick={() => abrir('url')}>Cambiar</button></div>
    </> : c.origen === 'ftp' ? <>
      <Fila i={Camera} t={`Usuario ${c.ftp.usuario}, carpeta ${c.ftp.carpeta}`} d="La cámara envía una foto por minuto" />
      <button type="button" className="btn o w" onClick={() => setAyuda(true)}>Cómo configurarla</button>
    </> : <p className="mute">Los socios no la ven y no se guarda nada suyo. Sus fotos anteriores se conservan.</p>}

    {!escribeUrl && c.origen !== 'http' && c.tiene_url && <Fila i={Camera} t={c.servidor ?? 'Dirección ilegible'} d="Dirección HTTP guardada, sin usar" fin={<button type="button" className="btn o" disabled={!!espera} onClick={quitar}>Quitar</button>} />}
    {error && <div className="mt"><Aviso>{error}</Aviso></div>}
    {prueba && <div className="mt"><Aviso ok={prueba.valida}>{prueba.valida ? `Funciona: ha llegado una imagen de ${peso(prueba.bytes ?? 0)}.` : `${prueba.motivo}.`}</Aviso></div>}
    {ayuda && <AyudaFtp numero={c.numero} ftp={c.ftp} jefe={jefe} cerrar={() => setAyuda(false)} />}
  </div>
}

/** Un número sin club. Solo le llega a un superadministrador (ORI-11). */
function Libre({ c, recargar }: { c: CamaraLibre; recargar: () => Promise<void> }) {
  const { ruta } = useClub()
  const { di } = useUI()
  const [hoja, setHoja] = useState<'asignar' | 'ayuda' | null>(null)
  const [nombre, setNombre] = useState('')
  const [origen, setOrigen] = useState<Origen>('ftp')
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const n = c.fotos_esperando
  const asignar = async (e: FormEvent) => {
    e.preventDefault()
    setOcupado(true); setError('')
    try {
      await api.post(`${ruta}/camaras`, { numero: c.numero, nombre, origen, ...(origen === 'http' && { url }) })
      di('Cámara asignada')
      await recargar()
    } catch (err) { setError(textoError(err)); setOcupado(false) }
  }
  return <div style={{ marginBottom: 28 }}>
    <Fila i={Camera} t={`Cámara ${c.numero}, sin asignar`} d={n ? `Hay ${fotos(n)} esperando` : 'No hay fotos esperando'} />
    <div className="g8"><button type="button" className="btn a w" onClick={() => setHoja('asignar')}>Asignar a este club</button><button type="button" className="btn o w" onClick={() => setHoja('ayuda')}>Cómo configurarla</button></div>
    {hoja === 'ayuda' && <AyudaFtp numero={c.numero} ftp={c.ftp} jefe cerrar={() => setHoja(null)} />}
    {hoja === 'asignar' && <Hoja t={`Asignar la cámara ${c.numero}`} cerrar={() => setHoja(null)}><form onSubmit={asignar}>
      <CampoNombre id="asignar-nombre" v={nombre} on={setNombre} />
      <div className="origen" role="group" aria-label="Origen de las fotos"><Seg v={origen} on={setOrigen} o={ORIGENES} /></div>
      {origen === 'http' && <CampoUrl id="asignar-url" v={url} on={setUrl} />}
      {n > 0 && (origen === 'ftp'
        ? <p className="mute" style={{ marginBottom: 14 }}>{n === 1 ? 'La foto que espera se guardará' : `Las ${n} fotos que esperan se guardarán`} en este club. Comprueba que la cámara es suya.</p>
        : <Aviso>{n === 1 ? 'La foto que espera se borrará' : `Las ${n} fotos que esperan se borrarán`}. Para conservarlas, elige FTP.</Aviso>)}
      {error && <Aviso>{error}</Aviso>}
      <button className="btn a w" disabled={ocupado}>{ocupado ? 'Un momento…' : 'Asignar'}</button>
    </form></Hoja>}
  </div>
}

/** De dónde salen las fotos de cada webcam. Solo aparece si el club tiene alguna, o si se le puede asignar. */
export function CamarasClub() {
  const { ruta } = useClub()
  const jefe = !!useUsuario().es_superadmin
  const l = useApi<CamarasConfig>(`${ruta}/camaras`)
  const ajuste = useMemo(() => l.datos ? desfase(l.datos.ahora, Date.now()) : 0, [l.datos])
  useSondeo(l.recargar, 30000)
  if (l.datos && !l.datos.camaras.length && !l.datos.libres.length) return null
  return <div className="mt">
    <h2 style={{ margin: '20px 0 4px' }}>Webcams</h2>
    <p className="mute" style={{ marginBottom: 14 }}>Elige de dónde salen las fotos de cada una. No es el vídeo en directo.</p>
    {l.datos && l.error && <Aviso>{l.error.texto} Lo que ves puede no estar al día.</Aviso>}
    <Carga de={l} n={2}>{d => <>
      {d.camaras.map(c => <Una key={c.numero} c={c} l={d} ahora={new Date(Date.now() + ajuste)} jefe={jefe} recargar={l.recargar} />)}
      {d.libres.map(c => <Libre key={c.numero} c={c} recargar={l.recargar} />)}
    </>}</Carga>
  </div>
}
