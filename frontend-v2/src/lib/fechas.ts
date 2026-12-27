/** La API devuelve fechas sin zona ("2027-01-03T10:00:00") que son hora local del club. */
const DIA = 864e5
export const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
const medianoche = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()

/** Días naturales desde hoy: 0 es hoy, 1 mañana, -1 ayer. */
export const diasHasta = (iso: string, ahora = new Date()) => Math.round((medianoche(new Date(iso)) - medianoche(ahora)) / DIA)
export const corta = (iso: string) => { const d = new Date(iso); return `${d.getDate()} ${MESES[d.getMonth()]}` }
export const larga = (iso: string) => new Date(iso).toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' })
export const diaSemana = (iso: string) => { const s = new Date(iso).toLocaleDateString('es-ES', { weekday: 'long' }); return s[0].toUpperCase() + s.slice(1) }
export const hora = (iso: string) => new Date(iso).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
export function relativa(iso: string, ahora = new Date()): string {
  const n = diasHasta(iso, ahora)
  if (n === 0) return 'hoy'
  if (n === 1) return 'mañana'
  if (n === -1) return 'ayer'
  if (Math.abs(n) > 30) return corta(iso)
  return n > 0 ? `en ${n} días` : `hace ${-n} días`
}
/** Para rellenar <input type="date"> y <input type="time"> sin pasar por UTC. */
export const soloFecha = (iso?: string | null) => iso?.slice(0, 10) ?? ''
export const soloHora = (iso?: string | null) => iso?.slice(11, 16) ?? ''
