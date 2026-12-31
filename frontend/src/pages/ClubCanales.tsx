import { useState, useEffect, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { useClubRole } from '../hooks/useClubRole'
import { ArrowLeft, Radio, Plane, QrCode, RefreshCw } from 'lucide-react'
import { CanalesService, CanalesPanel, Tecnologia } from '../services/canalesService'
import QRInvitadoModal from '../components/QRInvitadoModal'
import PanelCanales from '../components/PanelCanales'
import APIService from '../services/api'
import { CAMBIADA, EsYo } from '../utils/interferencias'
import '../styles/Canales.css'
import '../styles/ClubDetail.css'

interface Club {
  id: number
  nombre: string
  slug: string
}

export default function ClubCanales() {
  const { usuario } = useAuth()
  const { clubId } = useParams<{ clubId: string }>()
  const { role: _role } = useClubRole(clubId)
  const navigate = useNavigate()

  const [, setClub] = useState<Club | null>(null)
  const [panel, setPanel] = useState<CanalesPanel | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notificacion, setNotificacion] = useState<string | null>(null)
  const [mostrarQR, setMostrarQR] = useState(false)
  const [refrescando, setRefrescando] = useState(false)

  const cargarCanales = useCallback(async () => {
    if (!clubId) return
    try {
      const data = await CanalesService.obtenerPanel(parseInt(clubId))
      setPanel(data)
      setError('')
    } catch (err: any) {
      setError(err.message || 'Error al cargar canales')
    } finally {
      setLoading(false)
    }
  }, [clubId])

  useEffect(() => {
    if (!clubId) return
    const id = parseInt(clubId)
    APIService.get<Club>(`/clubes/${id}`).then(setClub).catch(() => {})
    cargarCanales()
  }, [clubId, cargarCanales])

  useEffect(() => {
    if (!clubId) return
    const interval = setInterval(cargarCanales, 5000)
    return () => clearInterval(interval)
  }, [clubId, cargarCanales])

  const mostrarNotificacion = (mensaje: string) => {
    setNotificacion(mensaje)
    setTimeout(() => setNotificacion(null), 4000)
  }

  const handleRefrescar = async () => {
    setRefrescando(true)
    try {
      await cargarCanales()
    } finally {
      setRefrescando(false)
    }
  }

  const esYo: EsYo = u => !u.es_invitado && u.usuario_id === usuario?.id

  /** Aplica el panel que devuelve el servidor. Si lo rechaza, dice por qué y vuelve a leer los canales. */
  const aplicar = async (peticion: Promise<CanalesPanel>, siFalla: string): Promise<CanalesPanel | null> => {
    try {
      const data = await peticion
      setPanel(data)
      return data
    } catch (err: any) {
      alert(err.message || siFalla)
      cargarCanales()
      return null
    }
  }

  const club = parseInt(clubId ?? '')

  const handleOcupar = (canal: number, subCanal: string | null, tecnologia: Tecnologia) =>
    aplicar(CanalesService.ocuparCanal(club, canal, subCanal, tecnologia), 'Error al ocupar canal')

  const handleLiberar = (canal: number) =>
    aplicar(CanalesService.liberarCanal(club, canal), 'Error al liberar canal')

  const handleCambiarTecnologia = async (tecnologia: Tecnologia) => {
    const data = await aplicar(CanalesService.cambiarTecnologia(club, tecnologia), 'Error al cambiar de gafas')
    if (data) mostrarNotificacion(CAMBIADA[tecnologia])
    return data !== null
  }

  const handleToggleVuelo = async (canal: number, etiqueta: string) => {
    const data = await aplicar(CanalesService.toggleVuelo(club, canal), 'Error al cambiar estado de vuelo')
    if (!data) return
    const volando = data.canales.some(c => c.usuarios.some(u => esYo(u, c.canal_numero) && u.en_vuelo))
    mostrarNotificacion(volando ? `Estás volando en ${etiqueta}` : `${etiqueta} — has aterrizado`)
  }

  return (
    <main className="form-main">
      <div className="canales-page">

        {/* Header */}
        <div className="header-actions">
          <button className="btn-back" onClick={() => navigate(-1)} aria-label="Volver">
            <ArrowLeft size={18} />
          </button>
          <h1>
            <Radio size={20} style={{ verticalAlign: 'middle', marginRight: '0.4rem' }} />
            Canal de Vuelo
          </h1>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <button
              className="btn-back"
              onClick={handleRefrescar}
              disabled={refrescando}
              title="Refrescar estado de los canales"
              aria-label="Refrescar estado de los canales"
            >
              <RefreshCw size={18} className={refrescando ? 'icon-spin' : undefined} />
            </button>
            <button
              className="btn-back"
              onClick={() => setMostrarQR(true)}
              title="Mostrar QR para invitar a un piloto"
              aria-label="Mostrar QR para invitado"
            >
              <QrCode size={20} />
            </button>
            <span className="canales-live-indicator" title="Actualización en tiempo real" />
          </div>
        </div>
        <p className="canales-desc">Coordina el uso de frecuencias con otros pilotos del club</p>

        {mostrarQR && clubId && (
          <QRInvitadoModal
            clubId={club}
            onClose={() => setMostrarQR(false)}
          />
        )}

        <PanelCanales
          panel={panel}
          esYo={esYo}
          onOcupar={handleOcupar}
          onLiberar={handleLiberar}
          onToggleVuelo={handleToggleVuelo}
          onCambiarTecnologia={handleCambiarTecnologia}
        >
          {notificacion && (
            <div className="canales-notificacion">
              <Plane size={14} />
              {notificacion}
            </div>
          )}
          {error && <div className="alert alert-error">{error}</div>}
          {loading && <div className="canales-loading">Cargando canales...</div>}
        </PanelCanales>
      </div>
    </main>
  )
}
