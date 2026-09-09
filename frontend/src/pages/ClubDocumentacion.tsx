import React, { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { DocumentacionService, DocumentacionResponse } from '../services/documentacionService'
import APIService from '../services/api'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import '../styles/ClubDetail.css'
import '../styles/Forms.css'
import '../styles/Documentacion.css'

interface FormState {
  rc_numero: string
  rc_fecha_vencimiento: string
  carnet_numero: string
  carnet_fecha_vencimiento: string
}

interface ClubSummary {
  id: number
  nombre: string
  ayuda_documentacion_md?: string | null
}

const emptyForm: FormState = {
  rc_numero: '',
  rc_fecha_vencimiento: '',
  carnet_numero: '',
  carnet_fecha_vencimiento: ''
}


const toDateInput = (value?: string | null): string => {
  if (!value) {
    return ''
  }
  return value.slice(0, 10)
}

export default function ClubDocumentacion() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [doc, setDoc] = useState<DocumentacionResponse | null>(null)
  const [form, setForm] = useState<FormState>(emptyForm)
  const [clubs, setClubs] = useState<ClubSummary[]>([])
  const [selectedClubId, setSelectedClubId] = useState<number | null>(null)
  const [helpOpen, setHelpOpen] = useState(false)

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      setLoading(true)
      setError(null)
      const [docResult, clubsData] = await Promise.all([
        DocumentacionService.getMe().catch((err) => err),
        APIService.get<ClubSummary[]>(`/clubes`)
      ])
      if (docResult && !(docResult instanceof Error)) {
        setDoc(docResult)
      } else {
        const message = docResult instanceof Error ? docResult.message : ''
        setDoc(null)
        setForm(emptyForm)
        if (message && !message.includes('404')) {
          setError(message || 'Error al cargar documentacion')
        }
      }
      setClubs(clubsData)
      if (clubsData.length > 0 && !selectedClubId) {
        setSelectedClubId(clubsData[0].id)
      }
      if (docResult && !(docResult instanceof Error)) {
        setForm({
          rc_numero: docResult.rc_numero || '',
          rc_fecha_vencimiento: toDateInput(docResult.rc_fecha_vencimiento),
          carnet_numero: docResult.carnet_numero || '',
          carnet_fecha_vencimiento: toDateInput(docResult.carnet_fecha_vencimiento)
        })
      }
    } catch (err) {
      const message = (err as Error).message
      if (message.includes('404')) {
        setDoc(null)
        setForm(emptyForm)
      } else {
        setError(message || 'Error al cargar documentacion')
      }
    } finally {
      setLoading(false)
    }
  }

  const documentacionCompleta = useMemo(() => {
    if (!doc) {
      return false
    }
    return Boolean(
      doc.rc_numero &&
      doc.rc_fecha_vencimiento &&
      doc.carnet_numero &&
      doc.carnet_fecha_vencimiento
    )
  }, [doc])

  const selectedClub = useMemo(() => {
    if (!selectedClubId) {
      return null
    }
    return clubs.find(c => c.id === selectedClubId) || null
  }, [clubs, selectedClubId])

  const handleChange = (key: keyof FormState, value: string) => {
    setForm(prev => ({
      ...prev,
      [key]: value
    }))
  }

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    try {
      setSaving(true)
      setError(null)
      setSuccess(null)

      const payload = new FormData()

      if (form.rc_numero) payload.append('rc_numero', form.rc_numero)
      if (form.rc_fecha_vencimiento) payload.append('rc_fecha_vencimiento', form.rc_fecha_vencimiento)
      if (form.carnet_numero) payload.append('carnet_numero', form.carnet_numero)
      if (form.carnet_fecha_vencimiento) payload.append('carnet_fecha_vencimiento', form.carnet_fecha_vencimiento)

      const updated = await DocumentacionService.upsertMe(payload)
      setDoc(updated)
      setSuccess('Documentacion actualizada correctamente')
    } catch (err) {
      setError((err as Error).message || 'Error al guardar la documentacion')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <>
        <main className="club-detail-main">
          <div className="club-detail-container">
            <div className="loading">Cargando...</div>
          </div>
        </main>
      </>
    )
  }

  return (
    <>
      <main className="club-detail-main">
        <div className="club-detail-container">
          <div className="header-actions">
            <button className="btn btn-back" onClick={() => navigate('/perfil')}>
              ← Volver al Perfil
            </button>
          </div>

          <div className="documentacion-header">
            <div>
              <h1>Documentacion Reglamentaria</h1>
              <p>Registra los datos de tu seguro y de tu numero de operador. Esta documentacion es valida para todos los clubes.</p>
            </div>
            <div className="documentacion-status">
              <span className={`status-pill ${documentacionCompleta ? 'ok' : 'pending'}`}>
                {documentacionCompleta ? 'Documentacion registrada' : 'No registrada'}
              </span>
            </div>
          </div>

          {error && <div className="alert alert-error">{error}</div>}
          {success && <div className="alert alert-success">{success}</div>}

          {clubs.length > 0 && (
            <div className="documentacion-club-select">
              <label htmlFor="clubHelpSelect">Ayuda del club</label>
              <div className="help-row">
                <select
                  id="clubHelpSelect"
                  value={selectedClubId ?? ''}
                  onChange={(e) => setSelectedClubId(Number(e.target.value))}
                  className="form-input"
                >
                  {clubs.map((club) => (
                    <option key={club.id} value={club.id}>
                      {club.nombre}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setHelpOpen(true)}
                  disabled={!selectedClub?.ayuda_documentacion_md}
                >
                  Ver ayuda
                </button>
              </div>
              {!selectedClub?.ayuda_documentacion_md && (
                <p className="help-muted">Este club no tiene ayuda configurada.</p>
              )}
            </div>
          )}

          <form className="documentacion-form" onSubmit={handleSubmit}>
            <div className="documentacion-grid">
              <section className="doc-card">
                <div className="doc-card-header">
                  <h2>Seguro</h2>
                </div>

                <div className="form-group">
                  <label>Numero de poliza</label>
                  <input
                    type="text"
                    value={form.rc_numero}
                    onChange={(e) => handleChange('rc_numero', e.target.value)}
                    placeholder="Ej: RC-123456"
                  />
                </div>

                <div className="form-group">
                  <label>Fecha de vencimiento</label>
                  <input
                    type="date"
                    value={form.rc_fecha_vencimiento}
                    onChange={(e) => handleChange('rc_fecha_vencimiento', e.target.value)}
                  />
                </div>

                <p className="file-hint">
                  Empresa de seguro recomendada:{' '}
                  <a href="https://www.coverdrone.com/" target="_blank" rel="noopener noreferrer">
                    coverdrone.com
                  </a>
                </p>
              </section>

              <section className="doc-card">
                <div className="doc-card-header">
                  <h2>Numero de Operador</h2>
                </div>

                <div className="form-group">
                  <label>Numero de Operador</label>
                  <input
                    type="text"
                    value={form.carnet_numero}
                    onChange={(e) => handleChange('carnet_numero', e.target.value)}
                    placeholder="Ej: ESP-OP-XXXXXXXX"
                  />
                </div>

                <div className="form-group">
                  <label>Fecha de vencimiento</label>
                  <input
                    type="date"
                    value={form.carnet_fecha_vencimiento}
                    onChange={(e) => handleChange('carnet_fecha_vencimiento', e.target.value)}
                  />
                </div>

                <p className="file-hint">
                  Registro de operadores UAS:{' '}
                  <a
                    href="https://sede.seguridadaerea.gob.es/sede-aesa/catalogo-de-procedimientos/registro-de-operadores-de-uas"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    sede.seguridadaerea.gob.es
                  </a>
                </p>
              </section>
            </div>

            <div className="form-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate('/perfil')}
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={saving}
              >
                {saving ? 'Guardando...' : 'Guardar documentacion'}
              </button>
            </div>
          </form>
        </div>
      </main>

      {helpOpen && selectedClub?.ayuda_documentacion_md && (
        <div className="help-modal-overlay" onClick={() => setHelpOpen(false)}>
          <div className="help-modal" onClick={(e) => e.stopPropagation()}>
            <div className="help-modal-header">
              <h2>Ayuda de {selectedClub.nombre}</h2>
              <button type="button" className="help-close" onClick={() => setHelpOpen(false)}>
                ×
              </button>
            </div>
            <div className="help-modal-body">
              {React.createElement(ReactMarkdown as any, { remarkPlugins: [remarkGfm], children: selectedClub.ayuda_documentacion_md })}
            </div>
          </div>
        </div>
      )}
    </>
  )
}
