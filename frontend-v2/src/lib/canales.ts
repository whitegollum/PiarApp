import type { CanalEstado, CanalUsuario } from './types'
import type { FpvSlotView } from './fpv'

export type EsYo = (u: CanalUsuario, canal: number) => boolean

export interface MiCanal { canal: number; subCanal: string | null; volando: boolean; otro: CanalUsuario | null }

/**
 * Dos pilotos interfieren si comparten canal, salvo que ambos usen subfrecuencias distintas
 * (O4-5 y O4-6). Quien no indica subfrecuencia ocupa el canal entero.
 */
export const interfieren = (a: string | null, b: string | null) => a === null || b === null || a === b

export function miCanal(canales: CanalEstado[], esYo: EsYo): MiCanal | null {
  for (const c of canales) {
    const yo = c.usuarios.find(u => esYo(u, c.canal_numero))
    if (yo) {
      const otro = c.usuarios.find(u => u !== yo && u.en_vuelo && interfieren(u.sub_canal, yo.sub_canal)) ?? null
      return { canal: c.canal_numero, subCanal: yo.sub_canal, volando: yo.en_vuelo, otro }
    }
  }
  return null
}

export const slotDe = (slots: FpvSlotView[], m: MiCanal | null) =>
  m ? slots.find(s => s.canalNumero === m.canal && (m.subCanal === null || s.subCanal === null || s.subCanal === m.subCanal)) ?? null : null
