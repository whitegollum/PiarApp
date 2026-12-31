import { ReactNode, useState } from 'react'
import { Plane, PlaneLanding, AlertTriangle, User } from 'lucide-react'
import type { CanalesPanel, Tecnologia } from '../services/canalesService'
import { useGafas } from '../hooks/useGafas'
import { FPV_SYSTEMS, FpvSlotView, FpvSystem, SIN_ELEGIR, buildSlotViews, tecnologiaDe } from '../utils/fpvSystems'
import { EsYo, Interferencia, MiCanal, deVecinos, miCanal, textoImpide, textoInterferencia } from '../utils/interferencias'
import TablaFrecuenciasModal from './TablaFrecuenciasModal'

const LETRERO: Record<Tecnologia, string> = { analogico: 'analógico', digital: 'digital' }

interface Props {
  panel: CanalesPanel | null
  esYo: EsYo
  /** Entre el aviso de RaceMode y la elección de gafas */
  cabecera?: ReactNode
  /** Entre la elección de gafas y los canales */
  children?: ReactNode
  onOcupar: (canal: number, subCanal: string | null, tecnologia: Tecnologia) => Promise<unknown>
  onLiberar: (canal: number) => Promise<unknown>
  onToggleVuelo: (canal: number, etiqueta: string) => Promise<unknown>
  /** Devuelve si el servidor lo ha aceptado */
  onCambiarTecnologia: (tecnologia: Tecnologia) => Promise<boolean>
}

/** Elección de gafas y rejilla de canales, para socios y para invitados. */
export default function PanelCanales({
  panel, esYo, cabecera, children, onOcupar, onLiberar, onToggleVuelo, onCambiarTecnologia,
}: Props) {
  const [gafas, setGafas] = useGafas()
  const [mostrarTabla, setMostrarTabla] = useState(false)
  const [ocupado, setOcupado] = useState(false)

  const sistema = gafas ?? SIN_ELEGIR
  const mio = panel && miCanal(panel.canales, esYo)
  // En un canal manda lo que sabe el servidor: puedes tener otras gafas elegidas en otro dispositivo
  const tecnologia = mio ? mio.tecnologia : gafas && tecnologiaDe(gafas)

  const hacer = async (accion: () => Promise<unknown>) => {
    setOcupado(true)
    try {
      await accion()
    } finally {
      setOcupado(false)
    }
  }

  const elegirGafas = (nuevas: FpvSystem) => hacer(async () => {
    const t = tecnologiaDe(nuevas)
    if (!mio || mio.tecnologia === t || await onCambiarTecnologia(t)) setGafas(nuevas)
  })

  return (
    <>
      <div className="canales-aviso-racemode">
        <AlertTriangle size={15} />
        <span>
          Recuerda configurar tus gafas siempre que sea posible en <strong>RaceMode</strong>, para maximizar la compatibilidad de frecuencias.{' '}
          <button type="button" className="canales-aviso-racemode-link" onClick={() => setMostrarTabla(true)}>
            Ver tabla de frecuencias
          </button>
        </span>
      </div>

      {mostrarTabla && <TablaFrecuenciasModal onClose={() => setMostrarTabla(false)} />}

      {cabecera}

      <div className="fpv-system-selector">
        <span className="fpv-system-label">Tu sistema FPV:</span>
        <div className="fpv-system-tabs">
          {FPV_SYSTEMS.map(s => (
            <button
              key={s.id}
              type="button"
              className={`fpv-tab${gafas === s.id ? ' fpv-tab-active' : ''}`}
              aria-pressed={gafas === s.id}
              onClick={() => elegirGafas(s.id)}
              disabled={!panel || ocupado || (!!mio?.volando && s.tecnologia !== mio.tecnologia)}
            >
              {s.label}
            </button>
          ))}
        </div>
        {!gafas && (
          <p className="canal-aviso-vuelo fpv-system-aviso">
            <AlertTriangle size={14} /> Elige tus gafas para poder entrar en un canal.
          </p>
        )}
        {mio?.volando && <p className="fpv-system-label fpv-system-aviso">Aterriza para cambiar entre analógico y digital.</p>}
      </div>

      {children}

      {panel && (
        <div className="canales-grid">
          {buildSlotViews(panel.canales, sistema).map(slot => {
            const dentro = slot.usuarios.some(u => esYo(u, slot.canalNumero))
            const vecinos = slot.label || dentro
              ? deVecinos(panel.canales, { canal: slot.canalNumero, subCanal: slot.subCanal, tecnologia }, esYo)
              : []
            return (
              <CanalCard
                key={slot.key}
                slot={slot}
                sistema={sistema}
                esYo={esYo}
                mio={dentro ? mio : null}
                vecinos={vecinos}
                ocupado={ocupado}
                puedeEntrar={!!gafas && !mio?.volando}
                onOcupar={() => hacer(async () => {
                  if (gafas) await onOcupar(slot.canalNumero, slot.subCanal, tecnologiaDe(gafas))
                })}
                onLiberar={() => hacer(() => onLiberar(slot.canalNumero))}
                onToggleVuelo={etiqueta => hacer(() => onToggleVuelo(slot.canalNumero, etiqueta))}
              />
            )
          })}
        </div>
      )}
    </>
  )
}

interface CanalCardProps {
  slot: FpvSlotView
  sistema: FpvSystem
  esYo: EsYo
  /** Solo si estoy en este canal */
  mio: MiCanal | null
  vecinos: Interferencia[]
  ocupado: boolean
  puedeEntrar: boolean
  onOcupar: () => void
  onLiberar: () => void
  onToggleVuelo: (etiqueta: string) => void
}

function CanalCard({ slot, sistema, esYo, mio, vecinos, ocupado, puedeEntrar, onOcupar, onLiberar, onToggleVuelo }: CanalCardProps) {
  // Mi canal se puede dejar, y se puede aterrizar, aunque las gafas elegidas no lo tengan
  const noDisponible = slot.label === null && !mio
  const interferido = vecinos.some(i => i.segura)
  const impiden = mio?.impiden ?? []
  const etiqueta = slot.label ?? (mio ? `Canal ${slot.canalNumero}` : 'N/D')

  const clases = ['canal-card']
  if (interferido) clases.push('canal-interferido')
  if (slot.enVuelo) clases.push('canal-en-vuelo')
  if (mio) clases.push('canal-activo')
  if (noDisponible) clases.push('canal-no-disponible')

  return (
    <div className={clases.join(' ')} role="group" aria-label={etiqueta}>
      <div className="canal-card-header">
        <div className="canal-header-info">
          <span className="canal-numero">{etiqueta}</span>
          {slot.freq && <span className="canal-freq">{slot.freq} MHz</span>}
          {mio && !slot.freq && <span className="canal-freq">No existe en las gafas elegidas</span>}
        </div>
        {slot.enVuelo && <span className="canal-badge-vuelo">EN VUELO</span>}
      </div>

      <div className="canal-pilotos">
        {slot.usuarios.length === 0 ? (
          interferido
            ? <p className="canal-ocupado">Ocupado</p>
            : <p className="canal-vacio">{vecinos.length ? 'Sin pilotos' : 'Sin pilotos — canal libre'}</p>
        ) : (
          <ul className="canal-lista-pilotos">
            {slot.usuarios.map((u, i) => (
              <li key={u.es_invitado ? `inv-${i}` : u.usuario_id} className={u.en_vuelo ? 'piloto-en-vuelo' : ''}>
                {u.en_vuelo ? <Plane size={13} /> : <User size={13} />}
                <span className={u.es_invitado ? 'invitado-nombre-pink' : undefined}>
                  {u.nombre}{esYo(u, slot.canalNumero) && ' (tú)'}
                </span>
                {u.tecnologia && <span className="canal-tecnologia">{LETRERO[u.tecnologia]}</span>}
                {u.en_vuelo && <span className="badge-en-vuelo">en vuelo</span>}
              </li>
            ))}
          </ul>
        )}
        {vecinos.filter(i => !impiden.some(x => x.canal === i.canal && x.nombre === i.nombre)).map((i, n) => (
          <p key={n} className={`canal-interferencia${i.segura ? ' segura' : ''}`}>
            <AlertTriangle size={14} />
            <span>{textoInterferencia(i, sistema)}{i.volando && ', en vuelo'}</span>
          </p>
        ))}
      </div>

      <div className="canal-acciones">
        {!mio ? (
          <button
            className="btn btn-primary btn-sm canal-btn-full"
            onClick={onOcupar}
            disabled={noDisponible || ocupado || !puedeEntrar}
            title={noDisponible ? 'Canal no disponible en este sistema' : undefined}
          >
            {noDisponible ? 'No disponible' : 'Entrar en canal'}
          </button>
        ) : (
          <>
            <button className="btn btn-secondary btn-sm" onClick={onLiberar} disabled={ocupado}>
              Salir
            </button>
            <button
              className={`btn btn-sm canal-btn-vuelo${mio.volando ? ' canal-btn-aterrizar' : ''}`}
              onClick={() => onToggleVuelo(etiqueta)}
              disabled={ocupado || (impiden.length > 0 && !mio.volando)}
            >
              {mio.volando
                ? <><PlaneLanding size={14} /> Aterrizar</>
                : <><Plane size={14} /> A volar</>
              }
            </button>
          </>
        )}
      </div>

      {mio && impiden.length > 0 && (
        <div className="canal-aviso-vuelo" role="alert">
          <AlertTriangle size={14} />
          <span>
            {impiden.map(i => textoImpide(i, mio, sistema)).join(' ')}{' '}
            {mio.volando ? 'Aterriza cuanto antes.' : 'No despegues.'}
          </span>
        </div>
      )}
    </div>
  )
}
