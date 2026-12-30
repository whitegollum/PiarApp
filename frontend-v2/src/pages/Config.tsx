import { useState } from 'react'
import { LocateFixed } from 'lucide-react'
import { api } from '../lib/api'
import { larga } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Club, Codigo } from '../lib/types'
import { useClub } from '../components/Club'
import { Campo, Formulario, nulo, numero, Valores } from '../components/Formulario'
import { CamarasClub } from '../components/CamarasClub'
import { Carga, Chips, Fila, Head, Interruptor, useAccion, useUI, Vacio } from '../components/ui'
import { KeyRound } from 'lucide-react'

type Tab = 'club' | 'campo' | 'codigo' | 'docs' | 'colores'
const NUMEROS = ['latitud', 'longitud']

/** Envía solo los campos que han cambiado, para no pisar lo que otro administrador haya guardado. */
export function cambios(club: Club, v: Valores, campos: Campo[]) {
  const d: Valores = {}
  for (const { k } of campos) {
    const n = NUMEROS.includes(k) ? numero(v[k]) : nulo(v[k]) ?? null
    if (n !== (nulo(club[k as keyof Club]) ?? null)) d[k] = n
  }
  return d
}

function Datos({ campos, pie }: { campos: Campo[]; pie?: (fijar: (v: Valores) => void) => JSX.Element }) {
  const { club, ruta, recargarClub } = useClub()
  const { di } = useUI()
  const [ini, setIni] = useState<Valores>({ ...club })
  return <Formulario key={`${ini.latitud},${ini.longitud}`} campos={campos} inicial={ini} boton="Guardar" enviar={async v => {
    const d = cambios(club, v, campos)
    if (Object.keys(d).length) { await api.put(ruta, d); await recargarClub() }
    di('Cambios guardados')
  }}>{pie?.(v => setIni(i => ({ ...i, ...v })))}</Formulario>
}

const Ubicacion = ({ fijar }: { fijar: (v: Valores) => void }) => {
  const { di } = useUI()
  return <button type="button" className="btn o w" onClick={() => navigator.geolocation ? navigator.geolocation.getCurrentPosition(p => { fijar({ latitud: +p.coords.latitude.toFixed(6), longitud: +p.coords.longitude.toFixed(6) }); di('Ubicación rellenada: pulsa Guardar') }, () => di('No se ha podido obtener tu ubicación')) : di('Este navegador no da la ubicación')}><LocateFixed size={20} />Usar mi ubicación actual</button>
}

function CodigoAcceso() {
  const { ruta } = useClub()
  const { di } = useUI()
  const [n, setN] = useState(0)
  const h = useApi<Codigo[]>(`${ruta}/instalacion/history`)
  return <><p className="mute" style={{ marginBottom: 14 }}>El código nuevo lo ven los socios en Inicio. El anterior queda en el historial.</p>
    <Formulario key={n} campos={[{ k: 'codigo', l: 'Código nuevo', req: true, auto: 'off' }, { k: 'descripcion', l: 'Nota', ph: 'Candado de la puerta' }]} boton="Cambiar código" enviar={async v => { await api.post(`${ruta}/instalacion/password`, { codigo: v.codigo, descripcion: nulo(v.descripcion) }); await h.recargar(); setN(n + 1); di('Código cambiado') }} />
    <h2 style={{ margin: '20px 0 4px' }}>Historial</h2><Carga de={h} n={1}>{l => l.length ? <>{l.map((c, i) => <Fila key={i} i={KeyRound} t={c.codigo} d={`Desde el ${larga(c.fecha_creacion)}`} fin={i === 0 ? <span className="tag mintb">Actual</span> : undefined} />)}</> : <Vacio>Todavía no hay ningún código.</Vacio>}</Carga></>
}

interface CfgAlertas { alertas_documentacion_enabled: boolean; alertas_doc_ausente_enabled: boolean }
function Avisos() {
  const { id } = useClub()
  const { hacer } = useAccion()
  const c = useApi<CfgAlertas>(`/clubs/${id}/alertas/config`)
  const pon = (d: Partial<CfgAlertas>) => hacer(async () => { await api.patch(`/clubs/${id}/alertas/config`, d); await c.recargar() })
  return <Carga de={c} n={1}>{v => <><Interruptor t="Avisar de documentos que caducan" v={v.alertas_documentacion_enabled} on={x => pon({ alertas_documentacion_enabled: x })} /><Interruptor t="Avisar de documentos que faltan" v={v.alertas_doc_ausente_enabled} on={x => pon({ alertas_doc_ausente_enabled: x })} /></>}</Carga>
}

export default function Config() {
  const { base } = useClub()
  const [tab, setTab] = useState<Tab>('club')
  return <section className="card estrecho"><Head t="Configuración" volver={`${base}/mas`} />
    <Chips v={tab} on={setTab} o={[['club', 'Club'], ['campo', 'Campo'], ['codigo', 'Código de acceso'], ['docs', 'Documentos'], ['colores', 'Colores']]} />
    {tab === 'club' && <Datos key="club" campos={[{ k: 'nombre', l: 'Nombre', req: true, largo: [3, 100] }, { k: 'descripcion', l: 'Descripción', t: 'area', largo: [0, 500] }, { k: 'logo_url', l: 'Logo', t: 'imagen' }, { k: 'email_contacto', l: 'Email de contacto', t: 'email' }, { k: 'telefono', l: 'Teléfono', t: 'tel' }, { k: 'sitio_web', l: 'Web', t: 'url', ph: 'https://' }]} />}
    {tab === 'campo' && <><Datos key="campo" campos={[{ k: 'pais', l: 'País', medio: true }, { k: 'region', l: 'Región', medio: true }, { k: 'latitud', l: 'Latitud', t: 'number', paso: 'any', min: -90, max: 90, medio: true }, { k: 'longitud', l: 'Longitud', t: 'number', paso: 'any', min: -180, max: 180, medio: true, ayuda: 'Se usa para el viento de Inicio' }, { k: 'rtsp_url', l: 'Dirección de la cámara', ph: 'https://…/stream.m3u8', ayuda: 'Para verla en el navegador tiene que ser HLS (.m3u8), no rtsp://' }]} pie={f => <Ubicacion fijar={f} />} /><CamarasClub /></>}
    {tab === 'codigo' && <CodigoAcceso />}
    {tab === 'docs' && <><Avisos /><div className="mt" /><Datos key="docs" campos={[{ k: 'ayuda_documentacion_md', l: 'Texto de ayuda para los socios', t: 'area', filas: 10, ayuda: 'Admite Markdown: títulos, listas y enlaces' }]} /></>}
    {tab === 'colores' && <><p className="mute" style={{ marginBottom: 14 }}>Son los colores del club en la versión clásica. Aquí el tema es siempre rosa.</p><Datos key="colores" campos={[{ k: 'color_primario', l: 'Principal', t: 'color' }, { k: 'color_secundario', l: 'Secundario', t: 'color' }, { k: 'color_acento', l: 'Acento', t: 'color' }]} /></>}
  </section>
}
