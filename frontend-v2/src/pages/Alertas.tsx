import { BellRing, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import { useApi } from '../lib/hooks'
import { Alerta, esDeDocumentos, Miembro } from '../lib/types'
import { useClub } from '../components/Club'
import { Ava } from '../components/Pig'
import { Carga, Head, Redondo, useAccion, Vacio } from '../components/ui'
import { fotoDe } from './Canales'

const GRAVEDAD: Record<string, [string, string]> = { critical: ['Urgente', 'redb'], danger: ['Importante', 'redb'], warning: ['Aviso', 'gold'] }

export default function Alertas() {
  const { id, base, socioDe } = useClub()
  const { hacer, ocupado } = useAccion()
  const al = useApi<{ alertas: Alerta[] }>(`/clubs/${id}/alertas?estado=activa&limit=200`)
  const ms = useApi<Miembro[]>(`/clubes/${id}/miembros?include_inactivos=true`)
  const nombre = (a: Alerta) => a.usuario?.nombre ?? socioDe(a.usuario_id)?.nombre ?? ms.datos?.find(m => m.usuario_id === a.usuario_id)?.usuario?.nombre_completo
  const resolver = (a: Alerta, accion: 'resolver' | 'ignorar') => hacer(async () => { await api.patch(`/alertas/${a.id}/resolver`, { accion }); await al.recargar() }, accion === 'resolver' ? 'Alerta resuelta' : 'Alerta ignorada')
  return <section className="card"><Head t="Alertas" volver={`${base}/mas`}><Redondo i={RefreshCw} l="Revisar documentos ahora" gira={ocupado} on={() => hacer(async () => { await api.post(`/clubs/${id}/alertas/generar`); await al.recargar() }, 'Documentos revisados')} /></Head>
    <Carga de={al}>{({ alertas: todas }) => { const alertas = todas.filter(esDeDocumentos); return alertas.length ? <div className="list d2" style={{ gap: 12 }}>{alertas.map(a => { const [t, c] = GRAVEDAD[a.severidad] ?? ['Aviso', 'gold']; return <article className="ev" key={a.id}><div className="foot"><span className="faces"><Ava uid={a.usuario_id} socioId={fotoDe(socioDe(a.usuario_id))} /><span>{nombre(a)}</span></span><span className={`tag ${c}`}>{t}</span></div><div><h3>{a.titulo}</h3>{a.descripcion && <p className="mute sm">{a.descripcion}</p>}</div><div className="btns"><button type="button" className="btn o" disabled={ocupado} onClick={() => resolver(a, 'ignorar')}>Ignorar</button><button type="button" className="btn" disabled={ocupado} onClick={() => resolver(a, 'resolver')}>Resuelta</button></div></article> })}</div>
      : <Vacio><BellRing size={20} style={{ marginBottom: 6 }} />No hay alertas activas.</Vacio> }}</Carga></section>
}
