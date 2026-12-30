import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowDown, CalendarDays, ChevronRight, Eye, EyeOff, Lock, Newspaper, Plane, Plus, QrCode, Radio, ShoppingBag, TriangleAlert, Video, WifiOff } from 'lucide-react'
import { useUsuario } from '../lib/auth'
import { avisoDeVuelo, libres, slotDe } from '../lib/canales'
import { diasHasta, relativa } from '../lib/fechas'
import { buildSlotViews, SIN_ELEGIR, tecnologiaDe } from '../lib/fpv'
import { useApi, useSondeo } from '../lib/hooks'
import type { Codigo, Documentacion, Evento, PuestoRanking, Reciente, Tarea } from '../lib/types'
import { Camara } from '../components/Camara'
import { useClub } from '../components/Club'
import { BotonVuelo, useGafas } from '../components/PanelCanales'
import { Ava, Hocico } from '../components/Pig'
import { Carga, Fila, Hoja, Huesos, Vacio } from '../components/ui'
import { TarjetaWebcams, useWebcams } from '../components/Webcam'
import { fotoDe, HojaQR } from './Canales'

interface Viento { wind_speed_10m: number; wind_gusts_10m: number; wind_direction_10m: number }
const RACHA_ALTA = 40
const PUNTOS = ['norte', 'noreste', 'este', 'sureste', 'sur', 'suroeste', 'oeste', 'noroeste']

function useViento(lat?: number | null, lon?: number | null) {
  const [v, setV] = useState<Viento | null>(null)
  const hay = typeof lat === 'number' && typeof lon === 'number'
  const pedir = useCallback(() => {
    if (!hay) return
    fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=wind_speed_10m,wind_direction_10m,wind_gusts_10m&wind_speed_unit=kmh`)
      .then(r => (r.ok ? r.json() : Promise.reject())).then(j => setV(j.current ?? null)).catch(() => setV(null))
  }, [hay, lat, lon])
  useEffect(pedir, [pedir])
  useSondeo(pedir, 6e5, hay)
  return { v, hay }
}

function Viento() {
  const { club, admin, base } = useClub()
  const { v, hay } = useViento(club.latitud, club.longitud)
  if (!v) return <div><span className="mute">Viento en el campo</span><h2 style={{ margin: '6px 0' }}>Sin datos ahora</h2>{!hay && admin && <Link className="more" to={`${base}/editar`}>Indica dónde está el campo</Link>}</div>
  const alta = v.wind_gusts_10m > RACHA_ALTA
  return <div className="foot" style={{ alignItems: 'flex-start' }}>
    <div><span className="mute">Viento en el campo</span><div className="big num">{Math.round(v.wind_speed_10m)} <small>km/h</small></div>
      <span className={`num ${alta ? 'red' : 'mint'}`}>Ráfagas de {Math.round(v.wind_gusts_10m)} km/h{alta ? ', vuela con cautela' : ''}</span></div>
    <span className="round" style={{ width: 58, height: 58 }} role="img" aria-label={`Viento del ${PUNTOS[Math.round(v.wind_direction_10m / 45) % 8]}`}><ArrowDown size={24} style={{ transform: `rotate(${v.wind_direction_10m}deg)` }} /></span>
  </div>
}

const ICONO = { noticia: Newspaper, evento: CalendarDays, producto: ShoppingBag }
const TIPO = { noticia: 'Noticia', evento: 'Evento', producto: 'Tienda' }

export default function Inicio() {
  const { club, base, ruta, panel, sinSenal, mio, esYo, volar, socioDe } = useClub()
  const yo = useUsuario()
  const [gafas] = useGafas()
  const sis = gafas ?? SIN_ELEGIR
  const [ver, setVer] = useState(false)
  const [hoja, setHoja] = useState<'qr' | 'camara' | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const codigo = useApi<Codigo>(`${ruta}/instalacion/password`)
  const eventos = useApi<Evento[]>(`${ruta}/eventos?limit=100`)
  const ranking = useApi<PuestoRanking[]>(`${ruta}/ranking`)
  const tareas = useApi<Tarea[]>(`${ruta}/tareas-comunitarias?estado=abierta`)
  const doc = useApi<Documentacion>('/documentacion/me')
  const rec = useApi<Reciente[]>(`${ruta}/contenido-reciente`)
  const webcams = useWebcams(ruta, 300000)  // cada 5 minutos, por los datos del móvil (VIS-14)

  const ahora = Date.now()
  const prox = eventos.datos?.filter(e => new Date(e.fecha_inicio).getTime() > ahora && e.estado !== 'cancelado').sort((a, b) => a.fecha_inicio.localeCompare(b.fecha_inicio))[0]
  const puesto = ranking.datos?.find(r => r.usuario_id === yo.id)
  const seguro = doc.datos?.rc_fecha_vencimiento ? diasHasta(doc.datos.rc_fecha_vencimiento) : null

  const slots = panel ? buildSlotViews(panel.canales, sis) : []
  const mi = slotDe(slots, mio)
  const conmigo = mi?.usuarios.filter(u => !esYo(u, mi.canalNumero)).map(u => u.nombre).join(', ')
  const otros = slots.filter(s => s !== mi && s.usuarios.some(u => !esYo(u, s.canalNumero)))
  const enAire = panel?.canales.reduce((n, c) => n + c.usuarios.filter(u => u.en_vuelo).length, 0) ?? 0
  const vacios = panel ? libres(slots, panel.canales, mio ? mio.tecnologia : gafas && tecnologiaDe(gafas), esYo) : 0
  const aviso = mio && avisoDeVuelo(mio, sis)

  return <>
    <div className="top">
      <Link className="logo" to="/" state={{ elegir: true }} aria-label="Mis clubes">{club.logo_url ? <img src={club.logo_url} alt="" /> : <Hocico />}</Link><span className="sp" />
      {codigo.datos && <button type="button" className="pill num" aria-label={`${ver ? 'Ocultar' : 'Mostrar'} código de acceso`} onClick={() => setVer(!ver)}><Lock size={18} />{ver ? codigo.datos.codigo : '••••'}{ver ? <EyeOff size={18} /> : <Eye size={18} />}</button>}
      <Link to="/perfil" aria-label="Tu perfil"><Ava uid={yo.id} socioId={fotoDe(socioDe(yo.id))} /></Link>
    </div>
    <div className="cols">
      <div className="stack">
        {aviso ? <Link className="banner alert" to={`${base}/canales`} role="alert"><TriangleAlert size={22} /><span><b>{aviso.titulo}</b>{aviso.detalle}</span><ChevronRight size={20} /></Link>
          : prox && <Link className="banner" to={`${base}/eventos/${prox.id}`}><span><b>{prox.nombre}, {relativa(prox.fecha_inicio)}</b>{prox.aforo_maximo ? prox.inscritos_count >= prox.aforo_maximo ? 'Completo, con lista de espera' : `Quedan ${prox.aforo_maximo - prox.inscritos_count} plazas` : `${prox.inscritos_count} apuntados`}</span><ChevronRight size={20} /></Link>}
        <section className="card">
          <Viento />
          <div className="acts">
            {mio ? <BotonVuelo c="act" m={mio} ocupado={ocupado} on={async () => { setOcupado(true); await volar(); setOcupado(false) }} /> : <Link className="act" to={`${base}/canales`}><Plane size={20} />A volar</Link>}
            <Link className="act" to={`${base}/canales`}><Radio size={20} />Canales</Link>
            <button type="button" className="act" onClick={() => setHoja('qr')}><QrCode size={20} />Invitar</button>
            {webcams.datos?.camaras.length ? <Link className="act" to={`${base}/webcams`}><Video size={20} />Cámara</Link>
              : <button type="button" className="act" onClick={() => setHoja('camara')}><Video size={20} />Cámara</button>}
          </div>
          {sinSenal && <p className="warn"><WifiOff size={20} />Sin conexión: los canales pueden no estar al día.</p>}
          {!panel ? !sinSenal && <Huesos n={2} /> : <>
            {mio ? <Link className="row" to={`${base}/canales`}><span className={`disc${mio.volando ? ' fly' : ''}`}>{mi?.label ?? mio.canal}</span><span className="t"><b>Tu canal</b><span className="mute sm num">{mi?.freq ? `${mi.freq} MHz` : 'Fuera de tus gafas'}{conmigo && `, con ${conmigo}`}</span></span><span className="e"><b className={mio.volando ? 'flyt' : ''}>{mio.volando ? 'En vuelo' : 'En tierra'}</b></span></Link>
              : <Link className="row" to={`${base}/canales`}><span className="disc off"><Plus size={20} /></span><span className="t"><b>Sin canal asignado</b><span className="mute sm">Entra en uno antes de volar</span></span></Link>}
            {otros.map(s => {
              const v = s.usuarios.find(u => u.en_vuelo), resto = s.usuarios.filter(u => u !== v).map(u => u.nombre).join(', ')
              return <Link className="row" key={s.key} to={`${base}/canales`}><span className={`disc ${v ? 'fly' : 'off'}`} style={{ fontSize: (s.label?.length ?? 0) > 3 ? 11 : 14 }}>{s.label ?? s.canalNumero}</span><span className="t"><b>{v?.nombre ?? resto}</b><span className="mute sm num">{s.freq ? `${s.freq} MHz` : 'Fuera de tus gafas'}{v && resto && `, con ${resto}`}</span></span><span className="e"><b className={v ? 'flyt' : ''}>{v ? 'En vuelo' : 'En tierra'}</b></span></Link>
            })}
            <div className="foot"><Link className="more" style={{ paddingTop: 12 }} to={`${base}/canales`}>{vacios} canales libres</Link><span className="sm mute">{enAire} en el aire</span></div>
          </>}
        </section>
        {/* Debajo de los botones de volar: al aparecer, no los mueve (VIS-4) */}
        <TarjetaWebcams w={webcams} ruta={ruta} base={base} />
      </div>
      <div className="stack">
        <section className="card"><div className="head"><h2>Tu actividad</h2></div><div className="rail">
          <Link className="mini" to={`${base}/ranking`}><span className="mute sm">Ranking</span><b>{puesto ? `${puesto.posicion}º` : 'Sin puntos'}</b></Link>
          {puesto && <Link className="mini" to={`${base}/ranking`}><span className="mute sm">Puntos</span><b className="num">{puesto.puntos_totales}</b></Link>}
          <Link className="mini" to={`${base}/tareas`}><span className="mute sm">Tareas</span><b>{tareas.datos?.length ?? 0} {tareas.datos?.length === 1 ? 'abierta' : 'abiertas'}</b></Link>
          <Link className="mini" to={`${base}/documentacion`}><span className="mute sm">Seguro RC</span><b className={`num ${seguro === null || seguro < 0 ? 'red' : ''}`}>{seguro === null ? doc.cargando ? '…' : 'Falta' : seguro < 0 ? 'Caducado' : `${seguro} días`}</b></Link>
        </div></section>
        <section className="card"><div className="head"><h2>Novedades</h2><Link className="more" style={{ paddingTop: 10 }} to={`${base}/noticias`}>Ver noticias</Link></div>
          <Carga de={rec}>{r => r.length ? <>{r.slice(0, 6).map(x => <Fila key={x.tipo + x.id} i={ICONO[x.tipo]} t={x.titulo} d={`${TIPO[x.tipo]} · ${relativa(x.fecha)}`} to={x.tipo === 'producto' ? `${base}/productos` : `${base}/${x.tipo}s/${x.id}`} />)}</> : <Vacio>Todavía no hay novedades.</Vacio>}</Carga>
        </section>
      </div>
    </div>
    {hoja === 'qr' && <HojaQR cerrar={() => setHoja(null)} />}
    {hoja === 'camara' && <Hoja t="Cámara del campo" cerrar={() => setHoja(null)}>{club.rtsp_url ? <Camara url={club.rtsp_url} /> : <Vacio>El club todavía no ha configurado la cámara.</Vacio>}</Hoja>}
  </>
}
