import { hora, relativa } from './fechas'
import type { CamaraRecogida } from './types'

/** Qué decir del último intento. Sin recogida activa o sin intentos, nada. */
export function ultimoIntento(c: CamaraRecogida, ahora = new Date()): { ok: boolean; texto: string } | null {
  if (!c.recogida_activa) return null
  if (!c.recogida_intento_en) return { ok: true, texto: 'La primera imagen se pedirá en menos de un minuto.' }
  const cuando = `${relativa(c.recogida_intento_en, ahora)} a las ${hora(c.recogida_intento_en)}`
  return c.recogida_error
    ? { ok: false, texto: `Último intento, ${cuando}: ${c.recogida_error}. Se repite cada minuto.` }
    : { ok: true, texto: `Última imagen recogida ${cuando}.` }
}
export const peso = (bytes: number) => bytes < 1e6 ? `${Math.max(1, Math.round(bytes / 1e3))} KB` : `${(bytes / 1e6).toFixed(1).replace('.', ',')} MB`
