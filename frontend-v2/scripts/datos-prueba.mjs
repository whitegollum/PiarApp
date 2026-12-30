// Rellena la pila LOCAL (docker-compose.local.yml) con un club de ejemplo.
//   node frontend-v2/scripts/datos-prueba.mjs
// Cuentas de prueba, solo para localhost: las dos de CUENTAS.
const URL_BASE = process.env.PIAR_URL ?? 'http://localhost:5182'
if (!['localhost', '127.0.0.1'].includes(new URL(URL_BASE).hostname)) throw new Error('Solo se puede usar contra localhost')
export const CUENTAS = {
  admin: { nombre_completo: 'Alex Romero', email: 'admin@example.com', password: 'vuelo-local-1' },
  piloto: { nombre_completo: 'Nora Vidal', email: 'piloto@example.com', password: 'vuelo-local-2' },
}
async function api(metodo, ruta, datos, token) {
  const form = datos instanceof FormData
  const r = await fetch(`${URL_BASE}/api${ruta}`, { method: metodo, headers: { ...(datos && !form && { 'Content-Type': 'application/json' }), ...(token && { Authorization: `Bearer ${token}` }) }, body: form ? datos : datos && JSON.stringify(datos) })
  const t = await r.text()
  if (!r.ok) throw new Error(`${metodo} ${ruta}: ${r.status} ${t}`)
  return t ? JSON.parse(t) : null
}
const entrar = async c => (await api('POST', '/auth/login', { email: c.email, password: c.password })).tokens.access_token
const dia = n => { const d = new Date(Date.now() + n * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }

await api('POST', '/auth/setup-admin', CUENTAS.admin)
const a = await entrar(CUENTAS.admin)
const club = await api('POST', '/clubes', { nombre: 'Cerdos Voladores', slug: 'cerdos-voladores', descripcion: 'Club de prueba en local' }, a)
const c = `/clubes/${club.id}`
await api('POST', `${c}/generar-datos-ejemplo`, {}, a)

await api('POST', '/auth/registro', CUENTAS.piloto)
const p = await entrar(CUENTAS.piloto)
await api('POST', `${c}/miembros/invitar`, { email: CUENTAS.piloto.email }, a)
const [inv] = await api('GET', '/auth/invitaciones/pendientes', null, p)
await api('POST', `/auth/invitaciones/aceptar/${inv.token}`, {}, p)

const ev = await api('POST', `${c}/eventos`, { nombre: 'Quedada de domingo', descripcion: 'Vuelo libre y barbacoa al terminar.', tipo: 'volar_grupo', fecha_inicio: `${dia(5)}T10:00:00`, fecha_fin: `${dia(5)}T14:00:00`, ubicacion: 'Campo de vuelo', aforo_maximo: 1 }, a)
await api('POST', `${c}/eventos/${ev.id}/asistencia`, { estado: 'inscrito' }, p)
const t = await api('POST', `${c}/tareas-comunitarias`, { titulo: 'Segar la pista', descripcion: 'La desbrozadora está en la caseta.', puntos: 30, prioridad: 'alta', max_participantes: 3 }, a)
await api('POST', `${c}/tareas-comunitarias/${t.id}/inscribirse`, null, p)
await api('POST', `${c}/tareas-comunitarias/${t.id}/aprobar`, null, a)
await api('POST', `${c}/tareas-comunitarias`, { titulo: 'Pintar la mesa de montaje', puntos: 20, prioridad: 'media' }, a)
// Un digital en vuelo en el 4 y un invitado analógico en el 7: con unas gafas u otras interfieren canales distintos
await api('POST', `${c}/canales/4/ocupar`, { tecnologia: 'digital' }, p)
await api('POST', `${c}/canales/4/vuelo`, null, p)
const { token_qr } = await api('GET', `${c}/qr-invitado`, null, a)
const { token } = await api('POST', '/invitados/unirse', { token_qr, nombre: 'Luis' })
await api('POST', `/invitados/${token}/clubes/${club.id}/canales/7/ocupar`, { tecnologia: 'analogico' })
console.log(`Listo: ${URL_BASE}/clubes/${club.id}`)
