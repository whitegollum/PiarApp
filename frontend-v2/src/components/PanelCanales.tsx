import { ReactNode, useState } from 'react'
import { Plane, PlaneLanding, RefreshCw, TriangleAlert, WifiOff } from 'lucide-react'
import { buildSlotViews, DISPLAY_ORDER, FPV_SYSTEMS, FpvSystem, getFreq, getGoggleLabel } from '../lib/fpv'
import { EsYo, MiCanal, slotDe } from '../lib/canales'
import type { CanalesPanel } from '../lib/types'
import { Aviso, Chips, Head, Hoja, Huesos, Redondo } from './ui'

const CORTO: Record<FpvSystem, string> = { raceband: 'RaceBand', dji: 'DJI Vista', o3: 'DJI O3', o4: 'DJI O4', walksnail: 'Walksnail' }

/** El sistema de gafas se guarda en el dispositivo, con la misma clave que el frontal clásico. */
export function useGafas() {
  const [sis, set] = useState<FpvSystem>(() => {
    const g = localStorage.getItem('piar_fpv_system')
    return g && g in DISPLAY_ORDER ? g as FpvSystem : 'raceband'
  })
  return [sis, (s: FpvSystem) => { set(s); localStorage.setItem('piar_fpv_system', s) }] as const
}

export function BotonVuelo({ m, on, ocupado, c = 'btn' }: { m: MiCanal; on: () => void; ocupado: boolean; c?: 'btn' | 'act' }) {
  // Aterrizar siempre está disponible; despegar no, si alguien vuela en tu frecuencia
  const cl = c === 'act' ? (m.volando ? 'act on' : 'act') : (m.volando ? 'btn g' : 'btn a')
  return <button type="button" className={cl} onClick={on} disabled={ocupado || (!!m.otro && !m.volando)}>{m.volando ? <PlaneLanding size={20} /> : <Plane size={20} />}{m.volando ? 'Aterrizar' : 'A volar'}</button>
}

function Tabla({ cerrar }: { cerrar: () => void }) {
  return <Hoja t="Tabla de frecuencias" cerrar={cerrar}><p className="mute sm" style={{ marginBottom: 12 }}>Cada fila es un mismo canal con el nombre y los MHz de cada sistema.</p><div className="scroll"><table>
    <thead><tr>{FPV_SYSTEMS.map(s => <th key={s.id} title={s.label}>{CORTO[s.id]}</th>)}</tr></thead>
    <tbody>{[1, 2, 3, 4, 5, 6, 7, 8].map(n => <tr key={n}>{FPV_SYSTEMS.map(s => <td key={s.id}><b>{getGoggleLabel(n, s.id) ?? '–'}</b><br /><span className="mute num">{getFreq(n, s.id)}</span></td>)}</tr>)}</tbody>
  </table></div></Hoja>
}

export function PanelCanales({ panel, sinSenal, mio, esYo, retrato, extra, entrar, dejar, volar, refrescar }: {
  panel: CanalesPanel | null; sinSenal: boolean; mio: MiCanal | null; esYo: EsYo; retrato: ReactNode; extra?: ReactNode
  entrar: (canal: number, sub: string | null) => Promise<void>; dejar: () => Promise<void>; volar: () => Promise<void>; refrescar: () => Promise<void>
}) {
  const [sis, setSis] = useGafas()
  const [tabla, setTabla] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const con = (fn: () => Promise<void>) => async () => { setOcupado(true); try { await fn() } finally { setOcupado(false) } }
  const slots = panel ? buildSlotViews(panel.canales, sis) : []
  const mi = slotDe(slots, mio)
  return <section className="card">
    <Head t="Canales">{extra}<Redondo i={RefreshCw} l="Actualizar" gira={ocupado} on={con(refrescar)} /></Head>
    {sinSenal && <div className="alerta" role="alert"><WifiOff size={20} /><span>Sin conexión. Lo que ves puede no estar al día: confirma de viva voz antes de volar.</span></div>}
    {!panel ? <Huesos n={5} /> : <>
      {mio && <div className={`mine${mio.otro ? ' bad' : ''}`}>
        <div className="foot"><div><span className="sm">Tu canal{mio.volando && ', en vuelo'}</span><div className="big">{mi?.label ?? `Canal ${mio.canal}`}</div><span className="num sm">{mi?.freq ? `${mi.freq} MHz` : 'No existe en las gafas elegidas'}</span></div>{retrato}</div>
        {mio.otro && <p className="warn" role="alert"><TriangleAlert size={20} />{mio.otro.nombre} está volando aquí. {mio.volando ? 'Aterriza cuanto antes.' : 'No despegues.'}</p>}
        <div className="two" style={{ marginTop: 14 }}><button type="button" className="btn o" style={{ boxShadow: 'inset 0 0 0 2px #fff6' }} disabled={ocupado || mio.volando} onClick={con(dejar)}>Salir</button><BotonVuelo m={mio} ocupado={ocupado} on={con(volar)} /></div>
      </div>}
      <p className="sm mute" style={{ marginBottom: 8 }}>Tus gafas</p>
      <Chips v={sis} on={setSis} o={FPV_SYSTEMS.map(s => [s.id, CORTO[s.id]])} />
      <div className="note"><TriangleAlert size={20} style={{ flex: 'none' }} /><span>Configura las gafas en RaceMode siempre que puedas. <button type="button" onClick={() => setTabla(true)}>Ver tabla de frecuencias</button></span></div>
      <div className="list d2">{slots.map(s => {
        const dentro = s === mi
        return <div className="item" key={s.key}>
          <span className="thumb" style={{ background: `var(--${s.enVuelo ? 'pink' : 'card'})`, color: s.enVuelo ? '#2a0618' : undefined, fontSize: (s.label?.length ?? 0) > 4 ? 16 : 21 }}>{s.label ?? '–'}</span>
          <span className="t"><h3 className="num">{s.freq ? `${s.freq} MHz` : 'No disponible'}</h3>
            {s.usuarios.length ? s.usuarios.map((u, i) => <p key={i}>{esYo(u, s.canalNumero) ? 'Tú' : u.nombre}{u.es_invitado && !esYo(u, s.canalNumero) && ' (invitado)'}{u.en_vuelo && <span className="pinkt"> en vuelo</span>}</p>)
              : <p>{s.label ? 'Libre' : 'Tus gafas no usan este canal'}</p>}</span>
          {dentro ? <span className="tag mintb">Tu canal</span> : s.label && <button type="button" className="btn" disabled={ocupado || !!mio?.volando} onClick={con(async () => { await entrar(s.canalNumero, s.subCanal); window.scrollTo({ top: 0, behavior: 'smooth' }) })}>Entrar</button>}
        </div>
      })}</div>
    </>}
    {tabla && <Tabla cerrar={() => setTabla(false)} />}
    {panel && !mio && !sinSenal && <p className="mute sm mt">Entra en un canal antes de despegar para que el resto te vea.</p>}
    {panel === null && sinSenal && <Aviso>No se ha podido cargar el panel.</Aviso>}
  </section>
}
