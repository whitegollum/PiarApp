/** Cliente de la API. Mismo backend y mismas claves de sesión que el frontal clásico. */
export const API = import.meta.env.VITE_API_URL || '/api'

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message) }
}

const CAMPOS: Record<string, string> = {
  nombre: 'Nombre', titulo: 'Título', contenido: 'Contenido', descripcion: 'Descripción', email: 'Email', motivo: 'Motivo',
  fecha_inicio: 'Fecha de inicio', fecha_fin: 'Fecha de fin', url_afiliacion: 'Enlace', password: 'Contraseña', puntos: 'Puntos',
}

/** FastAPI devuelve `detail` como texto o como lista de errores de validación. */
export function mensajeDeError(cuerpo: unknown, status: number): string {
  const detail = (cuerpo as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map(e => {
      const campo = String(e.loc?.[e.loc.length - 1] ?? '')
      return `${CAMPOS[campo] ?? campo}: ${String(e.msg).replace(/^Value error, /, '')}`
    }).join('. ')
  }
  return status >= 500 ? 'El servidor ha tenido un problema. Inténtalo de nuevo.' : `No se ha podido completar (error ${status}).`
}

export const sesion = {
  token: () => localStorage.getItem('access_token'),
  borrar() { for (const k of ['access_token', 'refresh_token', 'user']) localStorage.removeItem(k) },
}

let refrescando: Promise<boolean> | null = null
/** Varias peticiones pueden recibir un 401 a la vez: todas esperan al mismo refresco. */
function refrescar(): Promise<boolean> {
  refrescando ??= (async () => {
    const refresh_token = localStorage.getItem('refresh_token')
    if (!refresh_token) return false
    const r = await fetch(`${API}/auth/refresh-token`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token }),
    })
    if (!r.ok) {
      // Un fallo del servidor no debe cerrar la sesión; un token rechazado, sí
      if (r.status < 500) { sesion.borrar(); window.dispatchEvent(new Event('sesion-caducada')) }
      return false
    }
    localStorage.setItem('access_token', (await r.json()).access_token)
    return true
  })().finally(() => { refrescando = null })
  return refrescando
}

interface Opciones { publico?: boolean; reintento?: boolean; espera?: number; senal?: AbortSignal }

async function pedir(metodo: string, ruta: string, datos?: unknown, op: Opciones = {}): Promise<Response> {
  const headers: Record<string, string> = {}
  const token = sesion.token()
  if (!op.publico && token) headers.Authorization = `Bearer ${token}`
  const esForm = datos instanceof FormData
  if (datos !== undefined && !esForm) headers['Content-Type'] = 'application/json'
  let r: Response
  try {
    r = await fetch(API + ruta, { method: metodo, headers, body: datos === undefined ? undefined : esForm ? datos as FormData : JSON.stringify(datos), signal: op.senal ?? AbortSignal.timeout(op.espera ?? (esForm ? 60000 : 20000)) })
  } catch (e) {
    // El backend actual deja colgadas las peticiones que no superan su validación
    if (e instanceof DOMException && e.name === 'TimeoutError') throw new ApiError('El servidor no ha respondido. Revisa los datos e inténtalo de nuevo.', 0)
    throw new ApiError('No hay conexión con el servidor.', 0)
  }
  if (r.status === 401 && !op.publico && !op.reintento && await refrescar()) return pedir(metodo, ruta, datos, { ...op, reintento: true })
  if (!r.ok) throw new ApiError(mensajeDeError(await r.json().catch(() => null), r.status), r.status)
  return r
}

async function json<T>(metodo: string, ruta: string, datos?: unknown, op?: Opciones): Promise<T> {
  const texto = await (await pedir(metodo, ruta, datos, op)).text()
  return (texto ? JSON.parse(texto) : undefined) as T
}

export const api = {
  get: <T>(ruta: string, op?: Opciones) => json<T>('GET', ruta, undefined, op),
  post: <T = unknown>(ruta: string, datos?: unknown, op?: Opciones) => json<T>('POST', ruta, datos, op),
  put: <T = unknown>(ruta: string, datos: unknown) => json<T>('PUT', ruta, datos),
  patch: <T = unknown>(ruta: string, datos: unknown, op?: Opciones) => json<T>('PATCH', ruta, datos, op),
  del: <T = unknown>(ruta: string) => json<T>('DELETE', ruta),
  blob: async (ruta: string) => (await pedir('GET', ruta)).blob(),
  /** Un archivo con la hora que le da el servidor. La espera cuenta también la descarga, y se puede cancelar. */
  async archivo(ruta: string, { espera = 60000, senal }: { espera?: number; senal?: AbortSignal } = {}): Promise<{ blob: Blob; fecha: Date }> {
    const corte = new AbortController(), cortar = () => corte.abort()
    let agotado = false
    const reloj = setTimeout(() => { agotado = true; cortar() }, espera)
    senal?.addEventListener('abort', cortar)
    try {
      const r = await pedir('GET', ruta, undefined, { senal: corte.signal })
      return { blob: await r.blob(), fecha: new Date(r.headers.get('Last-Modified') ?? NaN) }
    } catch (e) {
      if (agotado) throw new ApiError('La descarga ha tardado demasiado. Inténtalo con mejor cobertura.', 0)
      throw e instanceof ApiError ? e : new ApiError('Se ha cortado la descarga.', 0)
    } finally {
      clearTimeout(reloj)
      senal?.removeEventListener('abort', cortar)
    }
  },
  async subirImagen(archivo: File) {
    const f = new FormData()
    f.append('file', archivo)
    const { url } = await json<{ url: string }>('POST', '/upload/imagen', f)
    // El backend responde con su dirección interna; la ruta relativa sirve en cualquier dominio
    return new URL(url, location.origin).pathname
  },
}

export function descargar(blob: Blob, nombre: string) {
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement('a'), { href: url, download: nombre })
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export const textoError = (e: unknown) => (e instanceof Error ? e.message : 'Ha ocurrido un error.')
