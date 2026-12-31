import { useState, useEffect, useCallback, useRef } from 'react'
import { useParams } from 'react-router-dom'
import { Radio, Plane, UserPlus, Pencil, Check, X, RefreshCw } from 'lucide-react'
import { InvitadosService, CanalesPanelInvitado } from '../services/invitadosService'
import type { Tecnologia } from '../services/canalesService'
import PanelCanales from '../components/PanelCanales'
import { CAMBIADA, EsYo } from '../utils/interferencias'
import '../styles/Canales.css'

type Paso = 'bienvenida' | 'panel'

export default function ClubCanalesInvitado() {
  const { tokenQr } = useParams<{ tokenQr: string }>()

  const [paso, setPaso] = useState<Paso>('bienvenida')
  const [nombre, setNombre] = useState('')
  const [sesionToken, setSesionToken] = useState<string | null>(null)
  const [clubId, setClubId] = useState<number | null>(null)
  const [panel, setPanel] = useState<CanalesPanelInvitado | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notificacion, setNotificacion] = useState<string | null>(null)
  const [refrescando, setRefrescando] = useState(false)

  // Estado de edición de nombre
  const [editandoNombre, setEditandoNombre] = useState(false)
  const [nombreEdicion, setNombreEdicion] = useState('')
  const inputEdicionRef = useRef<HTMLInputElement>(null)

  const mostrarNotificacion = (msg: string) => {
    setNotificacion(msg)
    setTimeout(() => setNotificacion(null), 4000)
  }

  const handleRefrescar = async () => {
    if (!sesionToken || !clubId) return
    setRefrescando(true)
    try {
      await cargarPanel(sesionToken, clubId)
    } finally {
      setRefrescando(false)
    }
  }

  const cargarPanel = useCallback(async (token: string, cid: number) => {
    try {
      const data = await InvitadosService.obtenerPanel(token, cid)
      setPanel(data)
    } catch {
      // silencioso en polling
    }
  }, [])

  // Polling cada 5 s una vez en el panel
  useEffect(() => {
    if (paso !== 'panel' || !sesionToken || !clubId) return
    cargarPanel(sesionToken, clubId)
    const id = setInterval(() => cargarPanel(sesionToken, clubId), 5000)
    return () => clearInterval(id)
  }, [paso, sesionToken, clubId, cargarPanel])

  // Focus automático al abrir la edición de nombre
  useEffect(() => {
    if (editandoNombre) {
      setTimeout(() => inputEdicionRef.current?.focus(), 50)
    }
  }, [editandoNombre])

  const handleUnirse = async () => {
    if (!tokenQr) return
    setLoading(true)
    setError('')
    try {
      const sesion = await InvitadosService.unirse(tokenQr, nombre.trim() || null)
      setSesionToken(sesion.token)
      setClubId(sesion.club_id)
      const data = await InvitadosService.obtenerPanel(sesion.token, sesion.club_id)
      setPanel(data)
      setPaso('panel')
    } catch (err: any) {
      setError(err.message || 'No se pudo acceder. El enlace puede ser inválido.')
    } finally {
      setLoading(false)
    }
  }

  // El pase no dice qué fila del panel es la mía: se reconoce por canal y nombre
  const esYo: EsYo = (u, canal) =>
    u.es_invitado && canal === panel?.mi_canal && u.sub_canal === panel.mi_sub_canal && u.nombre === panel.mi_nombre

  /** Aplica el panel que devuelve el servidor. Si lo rechaza, dice por qué y vuelve a leer los canales. */
  const aplicar = async (
    pedir: (token: string, cid: number) => Promise<CanalesPanelInvitado>,
    siFalla: string,
  ): Promise<CanalesPanelInvitado | null> => {
    if (!sesionToken || !clubId) return null
    try {
      const data = await pedir(sesionToken, clubId)
      setPanel(data)
      return data
    } catch (err: any) {
      alert(err.message || siFalla)
      cargarPanel(sesionToken, clubId)
      return null
    }
  }

  const handleOcupar = (canal: number, subCanal: string | null, tecnologia: Tecnologia) =>
    aplicar((t, c) => InvitadosService.ocuparCanal(t, c, canal, subCanal, tecnologia), 'Error al ocupar canal')

  const handleLiberar = () => aplicar(InvitadosService.liberarCanal, 'Error al liberar canal')

  const handleCambiarTecnologia = async (tecnologia: Tecnologia) => {
    const data = await aplicar((t, c) => InvitadosService.cambiarTecnologia(t, c, tecnologia), 'Error al cambiar de gafas')
    if (data) mostrarNotificacion(CAMBIADA[tecnologia])
    return data !== null
  }

  const handleToggleVuelo = async (_canal: number, etiqueta: string) => {
    const data = await aplicar(InvitadosService.toggleVuelo, 'Error al cambiar estado de vuelo')
    if (!data) return
    mostrarNotificacion(data.en_vuelo ? `${data.mi_nombre} está volando en ${etiqueta}` : `${etiqueta} — has aterrizado`)
  }

  const abrirEdicionNombre = () => {
    if (!panel) return
    // Quitar el prefijo "Cerdo " para mostrar solo el apellido en el input
    const nombreRaw = panel.mi_nombre.startsWith('Cerdo ')
      ? panel.mi_nombre.slice(6)
      : panel.mi_nombre
    setNombreEdicion(nombreRaw)
    setEditandoNombre(true)
  }

  const confirmarNombre = async () => {
    if (!sesionToken || !clubId) return
    try {
      const sesion = await InvitadosService.cambiarNombre(
        sesionToken,
        clubId,
        nombreEdicion.trim() || null,
      )
      setPanel((prev) => prev ? { ...prev, mi_nombre: sesion.nombre } : prev)
      setEditandoNombre(false)
    } catch (err: any) {
      alert(err.message || 'Error al cambiar nombre')
    }
  }

  const cancelarEdicion = () => setEditandoNombre(false)

  // ── Paso 1: Bienvenida ────────────────────────────────────────────────────
  if (paso === 'bienvenida') {
    return (
      <main className="form-main">
        <div className="canales-page invitado-bienvenida">
          <div className="invitado-welcome-card">
            <div className="invitado-welcome-icon">
              <UserPlus size={40} strokeWidth={1.5} />
            </div>
            <h1 className="invitado-welcome-title">Bienvenido al panel de vuelo</h1>
            <p className="invitado-welcome-desc">
              Podrás ver y ocupar canales de frecuencia sin necesidad de registrarte.
            </p>

            <div className="invitado-nombre-field">
              <label htmlFor="nombre-invitado">¿Cómo te llamamos?</label>
              <input
                id="nombre-invitado"
                type="text"
                placeholder="Tu nombre (opcional)"
                value={nombre}
                onChange={(e) => setNombre(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleUnirse()}
                maxLength={30}
                autoFocus
              />
              <p className="invitado-nombre-hint">
                Si lo dejas en blanco te asignamos un nombre creativo
              </p>
            </div>

            {error && <div className="alert alert-error">{error}</div>}

            <button
              className="btn btn-primary invitado-btn-entrar"
              onClick={handleUnirse}
              disabled={loading}
            >
              {loading ? 'Entrando…' : 'Entrar al panel de vuelo'}
            </button>
          </div>
        </div>
      </main>
    )
  }

  // ── Paso 2: Panel de canales ──────────────────────────────────────────────
  return (
    <main className="form-main">
      <div className="canales-page">

        <div className="header-actions">
          <button
            className="btn-back"
            onClick={handleRefrescar}
            disabled={refrescando}
            title="Refrescar estado de los canales"
            aria-label="Refrescar estado de los canales"
          >
            <RefreshCw size={18} className={refrescando ? 'icon-spin' : undefined} />
          </button>
          <h1>
            <Radio size={20} style={{ verticalAlign: 'middle', marginRight: '0.4rem' }} />
            Canal de Vuelo
          </h1>
          <span className="canales-live-indicator" title="Actualización automática" />
        </div>

        <PanelCanales
          panel={panel}
          esYo={esYo}
          onOcupar={handleOcupar}
          onLiberar={handleLiberar}
          onToggleVuelo={handleToggleVuelo}
          onCambiarTecnologia={handleCambiarTecnologia}
          cabecera={panel && (
              <div className="invitado-nombre-badge">
                <span className="canales-desc">Conectado como</span>
                {editandoNombre ? (
                  <div className="invitado-nombre-edit-row">
                    <span className="invitado-cerdo-prefix">Cerdo</span>
                    <input
                      ref={inputEdicionRef}
                      className="invitado-nombre-edit-input"
                      value={nombreEdicion}
                      onChange={(e) => setNombreEdicion(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') confirmarNombre()
                        if (e.key === 'Escape') cancelarEdicion()
                      }}
                      maxLength={30}
                      placeholder="nombre"
                    />
                    <button className="btn-back" onClick={confirmarNombre} title="Confirmar">
                      <Check size={16} />
                    </button>
                    <button className="btn-back" onClick={cancelarEdicion} title="Cancelar">
                      <X size={16} />
                    </button>
                  </div>
                ) : (
                  <button
                    className="invitado-nombre-btn"
                    onClick={abrirEdicionNombre}
                    title="Pulsa para cambiar tu nombre"
                  >
                    <span className="invitado-nombre-pink">{panel.mi_nombre}</span>
                    <Pencil size={13} />
                  </button>
                )}
              </div>
          )}
        >
          {notificacion && (
            <div className="canales-notificacion">
              <Plane size={14} />
              {notificacion}
            </div>
          )}
        </PanelCanales>
      </div>
    </main>
  )
}
