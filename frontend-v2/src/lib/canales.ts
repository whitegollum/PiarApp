import type { CanalEstado, CanalUsuario, Tecnologia } from './types'
import { FpvSlotView, FpvSystem, getGoggleLabel } from './fpv'

export type EsYo = (u: CanalUsuario, canal: number) => boolean

export interface Posicion { canal: number; subCanal: string | null; tecnologia: Tecnologia | null }
/** Otro piloto que me estorba. `segura` es falso si no se conoce la tecnología de alguno de los dos. */
export interface Interferencia { nombre: string; canal: number; subCanal: string | null; volando: boolean; segura: boolean }
export interface MiCanal extends Posicion {
  volando: boolean
  /** Quienes vuelan y me interfieren con seguridad: impiden despegar. Primero, los de mi canal. */
  impiden: Interferencia[]
  /** Los de los canales vecinos, vuelen o no. */
  vecinos: Interferencia[]
}

/** La misma regla que aplica el servidor al despegar. Aquí solo sirve para avisar antes. */
export function interferencia(a: Posicion, b: Posicion): 'segura' | 'posible' | null {
  const distancia = Math.abs(a.canal - b.canal)
  // O4-5 y O4-6 son dos frecuencias del canal 5. Quien no la indica ocupa el canal entero
  if (distancia === 0) return a.subCanal && b.subCanal && a.subCanal !== b.subCanal ? null : 'segura'
  if (distancia > 1) return null
  if (!a.tecnologia || !b.tecnologia) return 'posible'
  return a.tecnologia !== b.tecnologia ? 'segura' : null
}

/** Quienes me estorbarían en esa posición. Uno mismo no cuenta: sin tecnología conocida, se marcaría sus propios vecinos. */
function estorban(canales: CanalEstado[], yo: Posicion, esYo: EsYo): Interferencia[] {
  return canales.flatMap(c => c.usuarios.filter(u => !esYo(u, c.canal_numero)).flatMap(u => {
    const tipo = interferencia(yo, { canal: c.canal_numero, subCanal: u.sub_canal, tecnologia: u.tecnologia })
    return tipo ? [{ nombre: u.nombre, canal: c.canal_numero, subCanal: u.sub_canal, volando: u.en_vuelo, segura: tipo === 'segura' }] : []
  }))
}

export const deVecinos = (canales: CanalEstado[], yo: Posicion, esYo: EsYo) => estorban(canales, yo, esYo).filter(i => i.canal !== yo.canal)

export function miCanal(canales: CanalEstado[], esYo: EsYo): MiCanal | null {
  for (const c of canales) {
    const u = c.usuarios.find(x => esYo(x, c.canal_numero))
    if (!u) continue
    const yo: Posicion = { canal: c.canal_numero, subCanal: u.sub_canal, tecnologia: u.tecnologia }
    const todos = estorban(canales, yo, esYo)
    return {
      ...yo, volando: u.en_vuelo, vecinos: todos.filter(i => i.canal !== yo.canal),
      impiden: todos.filter(i => i.segura && i.volando).sort((a, b) => Math.abs(a.canal - yo.canal) - Math.abs(b.canal - yo.canal)),
    }
  }
  return null
}

export const slotDe = (slots: FpvSlotView[], m: MiCanal | null) =>
  m ? slots.find(s => s.canalNumero === m.canal && (m.subCanal === null || s.subCanal === null || s.subCanal === m.subCanal)) ?? null : null

/** Con el nombre de las gafas de quien mira. Si no lo tienen, el número (CNL-25). */
export const nombreDeCanal = (i: Pick<Interferencia, 'canal' | 'subCanal'>, sis: FpvSystem) =>
  `canal ${(sis === 'o4' && i.subCanal) || (getGoggleLabel(i.canal, sis) ?? i.canal)}`

export const textoInterferencia = (i: Interferencia, sis: FpvSystem) =>
  `${i.segura ? 'Interferencias' : 'Posibles interferencias'} con ${i.nombre} (${nombreDeCanal(i, sis)})`

export const textoImpide = (i: Interferencia, m: MiCanal, sis: FpvSystem) =>
  i.canal === m.canal ? `${i.nombre} está volando aquí.` : `${i.nombre} está volando en el ${nombreDeCanal(i, sis)} y te interfiere.`

/** El aviso de Inicio, que nombra a todos los que vuelan e interfieren. */
export function avisoDeVuelo(m: MiCanal, sis: FpvSystem): { titulo: string; detalle: string } | null {
  if (!m.impiden.length) return null
  const [i, ...mas] = m.impiden, nombres = m.impiden.map(x => x.nombre)
  const quien = mas.length ? `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]} están` : `${i.nombre} está`
  return {
    titulo: `${m.volando ? 'Aterriza' : 'No vueles'}: ${quien} en el aire`,
    detalle: mas.length ? m.impiden.map(x => `${x.nombre}, ${nombreDeCanal(x, sis)}`).join('. ') : i.canal === m.canal ? `Comparte contigo el ${nombreDeCanal(i, sis)}` : `Te interfiere desde el ${nombreDeCanal(i, sis)}`,
  }
}

/** Libre de verdad: las gafas lo tienen, no hay nadie y ningún vecino interfiere con seguridad (CNL-27). */
export const libres = (slots: FpvSlotView[], canales: CanalEstado[], tecnologia: Tecnologia | null, esYo: EsYo) =>
  slots.filter(s => s.label && !s.usuarios.length && !deVecinos(canales, { canal: s.canalNumero, subCanal: s.subCanal, tecnologia }, esYo).some(i => i.segura)).length

export const CAMBIADA: Record<Tecnologia, string> = { analogico: 'Los demás ya te ven como analógico', digital: 'Los demás ya te ven como digital' }
