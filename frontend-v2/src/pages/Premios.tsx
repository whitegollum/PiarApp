import { useState } from 'react'
import { Plus } from 'lucide-react'
import { api } from '../lib/api'
import { larga } from '../lib/fechas'
import { useApi } from '../lib/hooks'
import type { Periodo } from '../lib/types'
import { useClub } from '../components/Club'
import { Formulario, nulo } from '../components/Formulario'
import { Carga, Head, Hoja, Redondo, useAccion, useUI, Vacio } from '../components/ui'

const TIPOS: [string, string][] = [['mensual', 'Mensual'], ['trimestral', 'Trimestral'], ['semestral', 'Semestral'], ['anual', 'Anual']]
const ESTADO: Record<string, [string, string]> = { activo: ['Abierto', 'mintb'], cerrado: ['Por confirmar', 'gold'], confirmado: ['Entregado', ''] }

export default function Premios() {
  const { ruta, base } = useClub()
  const { pregunta } = useUI()
  const { hacer, ocupado } = useAccion()
  const [nuevo, setNuevo] = useState(false)
  const [premio, setPremio] = useState<Periodo | null>(null)
  const url = `${ruta}/periodos-premios`
  const ps = useApi<Periodo[]>(url)
  const paso = async (p: Periodo, que: 'cerrar' | 'confirmar') => {
    if (await pregunta(que === 'cerrar' ? 'Se cerrará el periodo y cada premio se asignará según el ranking.' : 'Se confirmarán los ganadores.', que === 'cerrar' ? 'Cerrar periodo' : 'Confirmar')) await hacer(async () => { await api.post(`${url}/${p.id}/${que}`); await ps.recargar() }, que === 'cerrar' ? 'Periodo cerrado' : 'Premios confirmados')
  }
  return <section className="card"><Head t="Premios" volver={`${base}/mas`}><Redondo p i={Plus} l="Crear periodo" on={() => setNuevo(true)} /></Head>
    <Carga de={ps}>{l => l.length ? <div className="list d2" style={{ gap: 12 }}>{l.map(p => { const [t, c] = ESTADO[p.estado] ?? [p.estado, '']; return <article className="ev" key={p.id}><div className="foot" style={{ alignItems: 'flex-start' }}><div><h3>{p.nombre}</h3><p className="mute sm">{larga(p.fecha_inicio)} a {larga(p.fecha_fin)}</p></div><span className={`tag ${c}`} style={{ flex: 'none' }}>{t}</span></div>
      {p.premios.length ? <div>{[...p.premios].sort((a, b) => a.posicion - b.posicion).map(x => <div className="row" key={x.id}><span className="disc num">{x.posicion}º</span><span className="t"><b>{x.nombre}</b><span className="mute sm">{x.nombre_usuario ?? x.descripcion ?? 'Sin ganador todavía'}</span></span></div>)}</div> : <p className="mute sm">Sin premios todavía.</p>}
      {p.estado === 'activo' && <div className="btns"><button type="button" className="btn o" onClick={() => setPremio(p)}>Añadir premio</button><button type="button" className="btn" disabled={ocupado} onClick={() => paso(p, 'cerrar')}>Cerrar</button></div>}
      {p.estado === 'cerrado' && <button type="button" className="btn a" disabled={ocupado} onClick={() => paso(p, 'confirmar')}>Confirmar ganadores</button>}</article> })}</div> : <Vacio>Crea un periodo para repartir premios según los puntos.</Vacio>}</Carga>
    {nuevo && <Hoja t="Crear periodo" cerrar={() => setNuevo(false)}><Formulario inicial={{ tipo: 'mensual' }} campos={[{ k: 'nombre', l: 'Nombre', req: true, largo: [3, 100], ph: 'Enero 2027' }, { k: 'desde', l: 'Desde', t: 'date', req: true, medio: true }, { k: 'hasta', l: 'Hasta', t: 'date', req: true, medio: true }, { k: 'tipo', l: 'Duración', t: 'lista', o: TIPOS }]} boton="Crear periodo" enviar={async v => {
      if (v.hasta < v.desde) throw new Error('El final tiene que ser posterior al inicio.')
      await api.post(url, { nombre: v.nombre, tipo: v.tipo, fecha_inicio: `${v.desde}T00:00:00`, fecha_fin: `${v.hasta}T23:59:59` }); await ps.recargar(); setNuevo(false)
    }} /></Hoja>}
    {premio && <Hoja t={`Premio de ${premio.nombre}`} cerrar={() => setPremio(null)}><Formulario inicial={{ posicion: premio.premios.length + 1 }} campos={[{ k: 'nombre', l: 'Premio', req: true, largo: [3, 100] }, { k: 'posicion', l: 'Para el puesto', t: 'number', req: true, min: 1 }, { k: 'descripcion', l: 'Descripción', t: 'area', filas: 2, largo: [0, 500] }]} boton="Añadir premio" enviar={async v => { await api.post(`${url}/${premio.id}/premios`, { nombre: v.nombre, posicion: Number(v.posicion), descripcion: nulo(v.descripcion) }); await ps.recargar(); setPremio(null) }} /></Hoja>}
  </section>
}
