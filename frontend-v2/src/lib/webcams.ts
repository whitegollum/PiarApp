import { MESES } from './fechas'
import type { VistaWebcam } from './types'

/** Más tiempo que esto sin una foto nueva, y se avisa: nadie debe tomarla por actual (VIS-11). */
export const LIMITE = 10 * 60e3
/** Lo que hay que sumar al reloj del móvil para tener la hora del servidor. */
export const desfase = (servidor: string, movil: number) => Date.parse(servidor) - movil
const MINUTO = 60e3, HORA = 60 * MINUTO, DIA = 24 * HORA

const partes = (f: Date, zona: string) => Object.fromEntries(
  new Intl.DateTimeFormat('en-GB', { timeZone: zona, year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
    .formatToParts(f).map(p => [p.type, p.value])) as Record<'year' | 'month' | 'day' | 'hour' | 'minute', string>

/** «30 dic, 16:52», en la hora del club y no en la del móvil. */
export function diaYHora(f: Date, zona: string, ahora: Date): string {
  const p = partes(f, zona), hoy = partes(ahora, zona)
  return `${p.day} ${MESES[+p.month - 1]}${p.year === hoy.year ? '' : ` ${p.year}`}, ${p.hour}:${p.minute}`
}
/** Solo la hora si es de hoy en el club. */
export function horaDeFoto(f: Date, zona: string, ahora: Date): string {
  const p = partes(f, zona), hoy = partes(ahora, zona)
  return p.year === hoy.year && p.month === hoy.month && p.day === hoy.day ? `${p.hour}:${p.minute}` : diaYHora(f, zona, ahora)
}
export function haceCuanto(ms: number): string {
  const di = (n: number, uno: string) => `Hace ${n} ${uno}${n === 1 ? '' : 's'}`
  if (ms < MINUTO) return 'Ahora mismo'
  if (ms < HORA) return di(Math.floor(ms / MINUTO), 'minuto')
  return ms < DIA ? di(Math.floor(ms / HORA), 'hora') : di(Math.floor(ms / DIA), 'día')
}

interface Fallo { texto: string; status: number }
interface Situacion { fallo?: Fallo | null; fecha?: Date; ahora: Date; zona: string }
/** Qué avisar sobre una foto. Primero la conexión: sin cobertura también envejece, y la cámara no tiene la culpa. */
export function avisoDeFoto({ fallo, fecha, ahora, zona }: Situacion): { texto: string; reintentar: boolean } | null {
  if (fallo) return { texto: fallo.status ? fallo.texto : fecha ? 'Sin conexión: puede haber fotos más nuevas.' : 'Sin conexión con el servidor.', reintentar: true }
  if (fecha && ahora.getTime() - fecha.getTime() > LIMITE) return { texto: `Sin fotos nuevas desde ${desde(fecha, zona, ahora)}.`, reintentar: false }
  return null
}
function desde(f: Date, zona: string, ahora: Date) {
  const h = horaDeFoto(f, zona, ahora)
  return h.includes(',') ? `el ${h}` : `las ${h}`
}

const PERIODO = { dia: 'Últimas 24 horas', mes: 'Últimos 30 días', anio: 'Último año' }
export const periodo = (v: Exclude<VistaWebcam, 'reciente'>, hasta: Date, zona: string, ahora: Date) => `${PERIODO[v]}, hasta el ${diaYHora(hasta, zona, ahora)}`
