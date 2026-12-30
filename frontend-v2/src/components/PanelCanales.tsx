import { ReactNode, useState } from 'react'
import { Plane, PlaneLanding, RefreshCw, TriangleAlert, WifiOff } from 'lucide-react'
import { buildSlotViews, FPV_SYSTEMS, FpvSystem, gafasGuardadas, getFreq, getGoggleLabel, SIN_ELEGIR, tecnologiaDe } from '../lib/fpv'
import { deVecinos, EsYo, Interferencia, MiCanal, slotDe, textoImpide, textoInterferencia } from '../lib/canales'
import type { CanalesPanel, Tecnologia } from '../lib/types'
import { Aviso, Chips, Head, Hoja, Huesos, Redondo } from './ui'

const LETRERO: Record<Tecnologia, string> = { analogico: 'analógico', digital: 'digital' }
// Los tres primeros usan los mismos canales: comparten columna
const COLUMNAS: [string, FpvSystem][] = [['Analógico, O4 (Race) y HDZero', 'analogico'], ...FPV_SYSTEMS.slice(3).map(s => [s.corto, s.id] as [string, FpvSystem])]

/** Se guarda en el dispositivo. Nulo si aún no se ha elegido. La clave antigua se conserva para poder volver atrás. */
export function useGafas() {
  const [sis, set] = useState(() => gafasGuardadas(localStorage.getItem('piar_gafas'), localStorage.getItem('piar_fpv_system')))
  return [sis, (s: FpvSystem) => { set(s); localStorage.setItem('piar_gafas', s) }] as const
}

export function BotonVuelo({ m, on, ocupado, c = 'btn' }: { m: MiCanal; on: () => void; ocupado: boolean; c?: 'btn' | 'act' }) {
  // Aterrizar siempre está disponible; despegar no, si vuela alguien que te interfiere
  const cl = c === 'act' ? (m.volando ? 'act on' : 'act') : (m.volando ? 'btn g' : 'btn a')
  return <button type="button" className={cl} onClick={on} disabled={ocupado || (!!m.impiden.length && !m.volando)}>{m.volando ? <PlaneLanding size={20} /> : <Plane size={20} />}{m.volando ? 'Aterrizar' : 'A volar'}</button>
}

function Tabla({ cerrar }: { cerrar: () => void }) {
  return <Hoja t="Tabla de frecuencias" cerrar={cerrar}><p className="mute sm" style={{ marginBottom: 12 }}>Cada fila es un mismo canal con el nombre y los MHz de cada sistema.</p><div className="scroll"><table>
    <thead><tr>{COLUMNAS.map(([l, s]) => <th key={s}>{l}</th>)}</tr></thead>
    <tbody>{[1, 2, 3, 4, 5, 6, 7, 8].map(n => <tr key={n}>{COLUMNAS.map(([, s]) => <td key={s}><b>{getGoggleLabel(n, s) ?? '–'}</b><br /><span className="mute num">{getFreq(n, s)}</span></td>)}</tr>)}</tbody>
  </table></div></Hoja>
}

const Interfiere = ({ i, sis }: { i: Interferencia; sis: FpvSystem }) =>
  <p className={`interf${i.segura ? ' si' : ''}`}><TriangleAlert size={16} /><span>{textoInterferencia(i, sis)}{i.volando && <span className="flyt">, en vuelo</span>}</span></p>

export function PanelCanales({ panel, sinSenal, mio, esYo, retrato, extra, entrar, dejar, volar, cambiarTecnologia, refrescar }: {
  panel: CanalesPanel | null; sinSenal: boolean; mio: MiCanal | null; esYo: EsYo; retrato: ReactNode; extra?: ReactNode
  entrar: (canal: number, sub: string | null, tecnologia: Tecnologia) => Promise<void>; dejar: () => Promise<unknown>; volar: () => Promise<unknown>
  /** Devuelve si el servidor lo ha aceptado. */
  cambiarTecnologia: (t: Tecnologia) => Promise<boolean>; refrescar: () => Promise<void>
}) {
  const [gafas, setGafas] = useGafas()
  const sis = gafas ?? SIN_ELEGIR
  const [tabla, setTabla] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const con = (fn: () => Promise<unknown>) => async () => { setOcupado(true); try { await fn() } finally { setOcupado(false) } }
  const slots = panel ? buildSlotViews(panel.canales, sis) : []
  const mi = slotDe(slots, mio)
  // En un canal manda lo que sabe el servidor: puedes tener otras gafas elegidas en otro dispositivo
  const tecnologia = mio ? mio.tecnologia : gafas && tecnologiaDe(gafas)
  const elegir = (s: FpvSystem) => con(async () => {
    const t = tecnologiaDe(s)
    if (!mio || mio.tecnologia === t || await cambiarTecnologia(t)) setGafas(s)
  })()
  return <section className="card">
    <Head t="Canales">{extra}<Redondo i={RefreshCw} l="Actualizar" gira={ocupado} on={con(refrescar)} /></Head>
    {sinSenal && <div className="alerta" role="alert"><WifiOff size={20} /><span>Sin conexión. Lo que ves puede no estar al día: confirma de viva voz antes de volar.</span></div>}
    {!panel ? <Huesos n={5} /> : <>
      {mio && <div className={`mine${mio.impiden.length ? ' bad' : ''}`}>
        <div className="foot"><div><span className="sm">Tu canal{mio.volando && ', en vuelo'}</span><div className="big">{mi?.label ?? `Canal ${mio.canal}`}</div><span className="num sm">{mi?.freq ? `${mi.freq} MHz` : 'No existe en las gafas elegidas'}</span></div>{retrato}</div>
        {!!mio.impiden.length && <p className="warn" role="alert"><TriangleAlert size={20} /><span>{mio.impiden.map(i => textoImpide(i, mio, sis)).join(' ')} {mio.volando ? 'Aterriza cuanto antes.' : 'No despegues.'}</span></p>}
        {mio.vecinos.filter(i => !mio.impiden.includes(i)).map((i, n) => <Interfiere key={n} i={i} sis={sis} />)}
        <div className="two" style={{ marginTop: 14 }}><button type="button" className="btn o" style={{ boxShadow: 'inset 0 0 0 2px #fff6' }} disabled={ocupado || mio.volando} onClick={con(dejar)}>Salir</button><BotonVuelo m={mio} ocupado={ocupado} on={con(volar)} /></div>
      </div>}
      <p className="sm mute" style={{ marginBottom: 8 }}>Tus gafas</p>
      <Chips v={gafas} on={elegir} o={FPV_SYSTEMS.map(s => [s.id, s.corto])} sin={s => ocupado || (!!mio?.volando && tecnologiaDe(s) !== mio.tecnologia)} />
      {!gafas && <p className="warn elige"><TriangleAlert size={20} />Elige tus gafas para poder entrar en un canal.</p>}
      {mio?.volando && <p className="mute sm elige">Aterriza para cambiar entre analógico y digital.</p>}
      <div className="note"><TriangleAlert size={20} style={{ flex: 'none' }} /><span>Configura las gafas en RaceMode siempre que puedas. <button type="button" onClick={() => setTabla(true)}>Ver tabla de frecuencias</button></span></div>
      <div className="list d2">{slots.map(s => {
        const dentro = s === mi
        const vecinos = s.label ? deVecinos(panel.canales, { canal: s.canalNumero, subCanal: s.subCanal, tecnologia }, esYo) : []
        return <div className="item" key={s.key}>
          <span className="thumb" style={{ background: `var(--${s.enVuelo ? 'fly' : 'card'})`, color: s.enVuelo ? '#2b1d00' : undefined, fontSize: (s.label?.length ?? 0) > 4 ? 16 : 21 }}>{s.label ?? '–'}</span>
          <span className="t"><h3 className="num">{s.freq ? `${s.freq} MHz` : 'No disponible'}</h3>
            {s.usuarios.length ? s.usuarios.map((u, i) => <p key={i}>{esYo(u, s.canalNumero) ? 'Tú' : u.nombre}{u.es_invitado && !esYo(u, s.canalNumero) && ' (invitado)'}{u.tecnologia && `, ${LETRERO[u.tecnologia]}`}{u.en_vuelo && <span className="flyt">, en vuelo</span>}</p>)
              : !s.label ? <p>Tus gafas no usan este canal</p> : vecinos.some(i => i.segura) ? <p><b>Ocupado</b></p> : !vecinos.length && <p>Libre</p>}
            {vecinos.map((i, n) => <Interfiere key={n} i={i} sis={sis} />)}</span>
          {dentro ? <span className="tag mintb">Tu canal</span> : s.label && <button type="button" className="btn" disabled={ocupado || !!mio?.volando || !gafas} onClick={con(async () => { if (gafas) await entrar(s.canalNumero, s.subCanal, tecnologiaDe(gafas)); window.scrollTo({ top: 0, behavior: 'smooth' }) })}>Entrar</button>}
        </div>
      })}</div>
    </>}
    {tabla && <Tabla cerrar={() => setTabla(false)} />}
    {panel && !mio && !sinSenal && <p className="mute sm mt">Entra en un canal antes de despegar para que el resto te vea.</p>}
    {panel === null && sinSenal && <Aviso>No se ha podido cargar el panel.</Aviso>}
  </section>
}
