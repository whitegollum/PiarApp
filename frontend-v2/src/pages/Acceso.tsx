import { ReactNode, useEffect, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { api, textoError } from '../lib/api'
import { useAuth } from '../lib/auth'
import { trasEntrar } from '../lib/autorizacion'
import { clearGoogleOAuthState, getStoredGoogleRedirect, getStoredGoogleState, startGoogleOAuth } from '../lib/google'
import type { Sesion } from '../lib/types'
import { Campo, Formulario, Valores } from '../components/Formulario'
import { Aviso, Huesos } from '../components/ui'

const publico = { publico: true }
const NOMBRE: Campo = { k: 'nombre_completo', l: 'Nombre completo', req: true, auto: 'name' }
const EMAIL: Campo = { k: 'email', l: 'Email', t: 'email', req: true, auto: 'email', ph: 'tu@email.com' }
const NUEVA: Campo[] = [
  { k: 'password', l: 'Contraseña', t: 'password', req: true, largo: [8, 200], auto: 'new-password', ayuda: 'Al menos 8 caracteres' },
  { k: 'repite', l: 'Repite la contraseña', t: 'password', req: true, largo: [8, 200], auto: 'new-password' },
]
const iguales = (v: Valores) => { if (v.password !== v.repite) throw new Error('Las contraseñas no coinciden.') }

export function Lamina({ t, children }: { t: string; children: ReactNode }) {
  return <main id="app" className="fuera"><div className="login">
    <div className="plate"><img src="/logo.png" alt="PiarApp, Cerdos Voladores" /></div>
    <section className="card"><h1 style={{ marginBottom: 18 }}>{t}</h1>{children}</section>
  </div></main>
}
const AEntrar = ({ t = 'Volver a la entrada' }) => <p className="c"><Link className="more" style={{ display: 'inline-block', paddingTop: 14 }} to="/auth/login">{t}</Link></p>

const LogoGoogle = () => <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true"><path fill="#4285F4" d="M45 24.5c0-1.600-.1-2.800-.4-4H24v7.500h12c-.2 2-1.500 4.900-4.400 6.900l6.700 5.200C42.500 36.400 45 31 45 24.500z" /><path fill="#34A853" d="M24 46c5.900 0 10.900-2 14.500-5.300l-6.900-5.300c-1.900 1.300-4.300 2.200-7.600 2.200-5.800 0-10.700-3.800-12.500-9.100l-7.100 5.500C8 41.200 15.400 46 24 46z" /><path fill="#FBBC05" d="M11.500 28.500c-.5-1.400-.7-2.900-.7-4.500s.3-3.100.7-4.500l-7.100-5.500C2.900 17 2 20.400 2 24s.9 7 2.400 10z" /><path fill="#EA4335" d="M24 10.400c4.100 0 6.900 1.800 8.500 3.300l6.200-6C34.900 4.100 29.900 2 24 2 15.400 2 8 6.800 4.400 14l7.100 5.500c1.800-5.300 6.700-9.100 12.500-9.100z" /></svg>

function BotonGoogle() {
  const [error, setError] = useState('')
  return <><p className="o-bien">o</p>{error && <Aviso>{error}</Aviso>}<button type="button" className="btn o w" onClick={() => { try { startGoogleOAuth() } catch (e) { setError(textoError(e)) } }}><LogoGoogle />Continuar con Google</button></>
}

export function Login() {
  const { usuario, entrar } = useAuth()
  const nav = useNavigate()
  const aviso = (useLocation().state as { aviso?: string } | null)?.aviso
  useEffect(() => {
    api.get<{ setup_required: boolean }>('/auth/setup-required', publico).then(r => { if (r.setup_required) nav('/auth/setup-inicial', { replace: true }) }).catch(() => {})
  }, [nav])
  if (usuario) return <Navigate to={trasEntrar()} replace />
  return <Lamina t="Entra en tu club">
    {aviso && <Aviso ok>{aviso}</Aviso>}
    <Formulario campos={[EMAIL, { k: 'password', l: 'Contraseña', t: 'password', req: true, auto: 'current-password' }]} boton="Entrar"
      enviar={async v => entrar(await api.post<Sesion>('/auth/login', { email: v.email, password: v.password }, publico))}>
      <BotonGoogle />
    </Formulario>
    <div className="foot" style={{ marginTop: 14, flexWrap: 'wrap' }}><Link className="more" to="/auth/recuperar-contrasena">Olvidé mi contraseña</Link><Link className="more" to="/auth/registro">Crear cuenta</Link></div>
  </Lamina>
}

export function Registro() {
  const nav = useNavigate()
  return <Lamina t="Crea tu cuenta">
    <Formulario campos={[NOMBRE, EMAIL, ...NUEVA]} boton="Crear cuenta" enviar={async v => {
      iguales(v)
      await api.post('/auth/registro', { nombre_completo: v.nombre_completo, email: v.email, password: v.password }, publico)
      nav('/auth/login', { state: { aviso: 'Cuenta creada. Ya puedes entrar.' } })
    }}><BotonGoogle /></Formulario><AEntrar t="Ya tengo cuenta" />
  </Lamina>
}

export function PrimerAcceso() {
  const { entrar } = useAuth()
  const nav = useNavigate()
  useEffect(() => { api.get<{ setup_required: boolean }>('/auth/setup-required', publico).then(r => { if (!r.setup_required) nav('/auth/login', { replace: true }) }).catch(() => {}) }, [nav])
  return <Lamina t="Crea el primer administrador">
    <Formulario campos={[NOMBRE, EMAIL, ...NUEVA]} boton="Crear administrador" enviar={async v => {
      iguales(v)
      await api.post('/auth/setup-admin', { nombre_completo: v.nombre_completo, email: v.email, password: v.password }, publico)
      entrar(await api.post<Sesion>('/auth/login', { email: v.email, password: v.password }, publico))
      nav(trasEntrar())
    }} />
  </Lamina>
}

export function Invitacion() {
  const token = useSearchParams()[0].get('token')
  const { entrar } = useAuth()
  const nav = useNavigate()
  const [inv, setInv] = useState<{ club_name: string; email: string } | null>(null)
  const [error, setError] = useState(token ? '' : 'El enlace de invitación no es válido.')
  useEffect(() => { if (token) api.get<{ club_name: string; email: string }>(`/auth/invitaciones/${encodeURIComponent(token)}`, publico).then(setInv).catch(e => setError(textoError(e))) }, [token])
  if (!inv) return <Lamina t="Invitación">{error ? <><Aviso>{error}</Aviso><AEntrar /></> : <Huesos n={1} />}</Lamina>
  return <Lamina t={`Únete a ${inv.club_name}`}>
    <Formulario inicial={{ email: inv.email }} campos={[{ ...EMAIL, fijo: true }, NOMBRE, ...NUEVA]} boton="Crear cuenta y entrar" enviar={async v => {
      iguales(v)
      entrar(await api.post<Sesion>('/auth/registrarse-desde-invitacion', { nombre_completo: v.nombre_completo, email: inv.email, password: v.password, invitacion_token: token }, publico))
      nav(trasEntrar())
    }} /><AEntrar t="Ya tengo cuenta" />
  </Lamina>
}

export function Google() {
  const [q] = useSearchParams()
  const { entrar } = useAuth()
  const nav = useNavigate()
  const [error, setError] = useState('')
  const hecho = useRef(false)
  useEffect(() => {
    if (hecho.current) return // el código de Google solo se puede canjear una vez
    hecho.current = true
    const code = q.get('code'), state = q.get('state'), guardado = getStoredGoogleState(), redirect_uri = getStoredGoogleRedirect()
    clearGoogleOAuthState()
    if (q.get('error')) return setError('Has cancelado la entrada con Google.')
    if (!code || !state || state !== guardado) return setError('No se ha podido comprobar la respuesta de Google. Inténtalo de nuevo.')
    api.post<Sesion>('/auth/google-oauth', { code, redirect_uri }, publico).then(s => { entrar(s); nav(trasEntrar(), { replace: true }) }).catch(e => setError(textoError(e)))
  }, [q, entrar, nav])
  return <Lamina t="Entrando con Google">{error ? <><Aviso>{error}</Aviso><AEntrar /></> : <Huesos n={1} />}</Lamina>
}

export function Recuperar() {
  const [hecho, setHecho] = useState(false)
  return <Lamina t="Recupera tu contraseña">
    {hecho ? <Aviso ok>Si hay una cuenta con ese email, recibirás un enlace para cambiar la contraseña.</Aviso>
      : <Formulario campos={[EMAIL]} boton="Enviar enlace" enviar={async v => { await api.post('/auth/solicitar-reset-contrasena', { email: v.email }, publico); setHecho(true) }} />}
    <AEntrar />
  </Lamina>
}

export function Restablecer() {
  const token = useSearchParams()[0].get('token') ?? ''
  const nav = useNavigate()
  const [valido, setValido] = useState<boolean | null>(token ? null : false)
  useEffect(() => { if (token) api.get<{ valid: boolean }>(`/auth/validar-reset-token?token=${encodeURIComponent(token)}`, publico).then(r => setValido(r.valid)).catch(() => setValido(false)) }, [token])
  return <Lamina t="Nueva contraseña">
    {valido === null ? <Huesos n={1} /> : !valido ? <><Aviso>El enlace no es válido o ha caducado.</Aviso><Link className="btn w" to="/auth/recuperar-contrasena">Pedir otro enlace</Link></>
      : <Formulario campos={NUEVA} boton="Guardar contraseña" enviar={async v => {
        iguales(v)
        await api.post('/auth/reset-contrasena', { token, nueva_contrasena: v.password }, publico)
        nav('/auth/login', { state: { aviso: 'Contraseña cambiada. Ya puedes entrar.' } })
      }} />}
    <AEntrar />
  </Lamina>
}
