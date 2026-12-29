/** Entrar en otra web (Robots) con la cuenta de PiarApp. Contrato: docs/especificaciones/peticion-piarapp.md */
const CLAVE = 'autorizacion_pendiente'

export interface Peticion { client_id: string; redirect_uri: string; state: string; code_challenge: string; code_challenge_method: string }

/** Los parámetros de /autorizar, o null si falta alguno. Quién pide y adónde se vuelve lo comprueba la API. */
export function leerPeticion(search: string): Peticion | null {
  const q = new URLSearchParams(search)
  const v = (k: string) => q.get(k) ?? ''
  const p = { client_id: v('client_id'), redirect_uri: v('redirect_uri'), state: v('state'), code_challenge: v('code_challenge'), code_challenge_method: v('code_challenge_method') }
  return v('response_type') === 'code' && p.code_challenge_method === 'S256' && Object.values(p).every(Boolean) ? p : null
}

/** Solo con una dirección de vuelta que la API ya haya dado por buena. */
export function destinoAlCancelar(p: Peticion) {
  const q = new URLSearchParams({ error: 'access_denied', state: p.state })
  return `${p.redirect_uri}${p.redirect_uri.includes('?') ? '&' : '?'}${q}`
}

/* Se guarda en la pestaña, como el state de Google, para sobrevivir a la ida y vuelta. */
export const guardarPendiente = (search: string) => sessionStorage.setItem(CLAVE, search)
export const olvidarPendiente = () => sessionStorage.removeItem(CLAVE)
/** Adónde ir después de entrar: a la autorización a medias, si la hay, o al inicio. */
export function trasEntrar() {
  const search = sessionStorage.getItem(CLAVE)
  return search === null ? '/' : `/autorizar${search}`
}
