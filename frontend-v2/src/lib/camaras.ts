import type { CamaraConfig, Origen } from './types'
import { avisoDeFoto, haceCuanto, horaDeFoto } from './webcams'

export const ORIGENES: [Origen, string][] = [['desactivada', 'Desactivada'], ['ftp', 'FTP'], ['http', 'HTTP']]
export const peso = (bytes: number) => bytes < 1e6 ? `${Math.max(1, Math.round(bytes / 1e3))} KB` : `${(bytes / 1e6).toFixed(1).replace('.', ',')} MB`
export const fotos = (n: number) => n === 1 ? '1 foto' : `${n} fotos`

/** Cuándo llegó la última foto. Solo es un aviso si la cámara está activa (ORI-10). */
export function ultimaFoto(c: Pick<CamaraConfig, 'origen' | 'ultima_imagen_en'>, ahora: Date, zona: string): { aviso: boolean; texto: string } {
  if (!c.ultima_imagen_en) return { aviso: false, texto: 'Todavía no ha llegado ninguna foto.' }
  const fecha = new Date(c.ultima_imagen_en), hora = horaDeFoto(fecha, zona, ahora)
  const aviso = c.origen === 'desactivada' ? null : avisoDeFoto({ fecha, ahora, zona })
  return aviso ? { aviso: true, texto: aviso.texto } : { aviso: false, texto: `Última foto: ${haceCuanto(ahora.getTime() - fecha.getTime()).toLowerCase()} · ${hora}` }
}

/** Qué decir del último intento de recogida. Sin origen HTTP o sin intentos, nada malo. */
export function ultimoIntento(c: CamaraConfig, ahora: Date, zona: string): { ok: boolean; texto: string } | null {
  if (c.origen !== 'http') return null
  if (!c.recogida_intento_en) return { ok: true, texto: 'La primera foto se pedirá en menos de un minuto.' }
  const hora = horaDeFoto(new Date(c.recogida_intento_en), zona, ahora)
  return c.recogida_error
    ? { ok: false, texto: `Último intento, ${hora}: ${c.recogida_error}. Se repite cada minuto.` }
    : { ok: true, texto: `La cámara responde. Último intento, ${hora}.` }
}

const APAGAR = 'Apaga también el envío en la cámara, para no gastar datos.'
const MEZCLA = 'Si es otra cámara, los vídeos tendrán fotos de las dos hasta que las antiguas salgan del periodo.'
/** Qué pasa al cambiar de origen, para pedir confirmación (ORI-9). */
export function alCambiar(de: Origen, a: Origen): string {
  if (a === 'desactivada') return `Los socios dejarán de verla y no se guardarán más fotos suyas. Las que ya hay se conservan.${de === 'ftp' ? ` ${APAGAR}` : ''}`
  const nueva = a === 'ftp' ? 'Se guardarán las fotos que la cámara envíe por FTP' : 'PiarApp pedirá una foto por minuto a la dirección guardada'
  const deja = de === 'http' ? ' y se dejarán de pedir a su dirección' : de === 'ftp' ? ' y no se guardará lo que envíe por FTP' : ', y los socios volverán a verla'
  return `${nueva}${deja}. Las fotos que ya hay se conservan. ${MEZCLA}${de === 'ftp' ? ` ${APAGAR}` : ''}`
}

const FTP = 'docker compose --env-file .env -f ftp-camaras/docker-compose.yml'
/** Los comandos de docs/DEPLOYMENT.md para esta cámara. Una prueba comprueba que coinciden (ORI-17). */
export function comandos(numero: number): { para: string; detalle?: string; orden: string }[] {
  if (numero !== 1 && numero !== 2) throw new Error('Solo hay dos cámaras')
  return [
    { para: 'Crear su contraseña', detalle: 'Se ve una sola vez: escríbela en la cámara. Si responde que la cámara ya existe, usa el siguiente.', orden: `${FTP} run --rm alta ${numero}` },
    { para: 'Cambiar su contraseña', detalle: 'La anterior deja de valer.', orden: `${FTP} run --rm alta ${numero} --cambiar` },
    { para: 'Ver qué está llegando', orden: `${FTP} logs --tail 30 ftp` },
    { para: 'Arrancar el servidor FTP, si está parado', orden: `${FTP} up -d` },
  ]
}
