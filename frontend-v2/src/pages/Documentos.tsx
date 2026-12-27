import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Download, FileText } from 'lucide-react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api, descargar } from '../lib/api'
import { diasHasta, larga, soloFecha } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Club, Documentacion } from '../lib/types'
import { Formulario } from '../components/Formulario'
import { Aviso, Head, Hoja, Huesos, Redondo, useAccion, useUI } from '../components/ui'

const DOCS = [
  { k: 'rc', t: 'Seguro RC', l: 'Número de póliza', url: 'https://www.coverdrone.com/', enlace: 'Contratar en coverdrone.com' },
  { k: 'carnet', t: 'Operador', l: 'Número de operador', url: 'https://sede.seguridadaerea.gob.es/sede-aesa/catalogo-de-procedimientos/registro-de-operadores-de-uas', enlace: 'Registro de operadores en AESA' },
] as const
type K = typeof DOCS[number]['k']
export const estadoDoc = (dias: number | null) => dias === null ? ['Falta', 'redb'] : dias < 0 ? ['Caducado', 'redb'] : dias <= 30 ? ['Caduca pronto', 'gold'] : ['En regla', 'mintb']

export default function Documentos() {
  const { clubId } = useParams()
  const doc = useApi<Documentacion>('/documentacion/me')
  const club = useApi<Club>(clubId ? `/clubes/${clubId}` : null)
  const { di } = useUI()
  const { hacer } = useAccion()
  const [ed, setEd] = useState<K | null>(null)
  const d = doc.datos
  const editado = DOCS.find(x => x.k === ed)
  // Un 404 significa que aún no se ha registrado nada
  const listo = d || doc.error?.status === 404
  return <><section className="card" style={{ marginBottom: 14 }}><Head t="Documentos" volver={clubId ? `/clubes/${clubId}/mas` : '/perfil'} /><p className="mute">Valen para todos tus clubes.</p></section>
    {!listo ? doc.error ? <Aviso>{doc.error.texto}</Aviso> : <section className="card"><Huesos n={2} /></section> : <div className="cols stack">{DOCS.map(({ k, t, l, url, enlace }) => {
      const num = d?.[`${k}_numero`], vence = d?.[`${k}_fecha_vencimiento`], dias = vence ? diasHasta(vence) : null, [txt, c] = estadoDoc(dias)
      // El número de operador puede no tener fecha: con el número basta
      const [et, cl] = num && dias === null ? ['Sin fecha', 'gold'] : [txt, c]
      return <section className="card" key={k}><div className="head"><h2>{t}</h2><span className={`tag ${cl}`} style={{ flex: 'none' }}>{et}</span></div>
        {dias !== null && <><div className="big num">{dias < 0 ? `Hace ${-dias}` : dias} <small>{Math.abs(dias) === 1 ? 'día' : 'días'}</small></div><p className="mute sm">{dias < 0 ? 'Venció' : 'Vence'} el {larga(vence!)}</p></>}
        <div className="row"><span className="sq"><FileText size={20} /></span><span className="t"><b>{num || 'Sin registrar'}</b><span className="mute sm">{l}</span></span>{d?.[`${k}_tiene_archivo`] && <Redondo i={Download} l={`Descargar ${t}`} on={() => hacer(async () => { const b = await api.blob(`/documentacion/me/${k}`); descargar(b, `${k}.${b.type.split('/')[1] ?? 'pdf'}`) })} />}</div>
        <button type="button" className="btn w" onClick={() => setEd(k)}>{num ? 'Actualizar datos' : 'Añadir datos'}</button>
        <p className="c"><a className="more" style={{ display: 'inline-block', paddingTop: 14 }} href={url} target="_blank" rel="noopener noreferrer">{enlace}</a></p></section>
    })}</div>}
    {club.datos?.ayuda_documentacion_md && <section className="card md txt" style={{ marginTop: 14 }}><h2>Ayuda del club</h2><Markdown remarkPlugins={[remarkGfm]}>{club.datos.ayuda_documentacion_md}</Markdown></section>}
    {editado && <Hoja t={editado.t} cerrar={() => setEd(null)}><Formulario inicial={{ numero: d?.[`${editado.k}_numero`], fecha: soloFecha(d?.[`${editado.k}_fecha_vencimiento`]) }} campos={[{ k: 'numero', l: editado.l, req: true }, { k: 'fecha', l: 'Fecha de vencimiento', t: 'date', req: editado.k === 'rc' }]} boton="Guardar" enviar={async v => {
      const f = new FormData()
      f.append(`${editado.k}_numero`, v.numero); f.append(`${editado.k}_fecha_vencimiento`, v.fecha ?? '')
      await api.post('/documentacion/me', f); await doc.recargar(); di('Documento guardado'); setEd(null)
    }} /></Hoja>}</>
}
