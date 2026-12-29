import { useEffect, useMemo } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { destinoAlCancelar, guardarPendiente, leerPeticion, olvidarPendiente } from '../lib/autorizacion'
import { useApi } from '../lib/hooks'
import { Aviso, Carga, Huesos, useAccion } from '../components/ui'
import { Lamina } from './Acceso'

/** Otra web (Robots) pide saber quién eres. No se sale de aquí sin que la API valide la dirección de vuelta. */
export default function Autorizar() {
  const { search } = useLocation()
  const { usuario, salir } = useAuth()
  const nav = useNavigate()
  const { hacer, ocupado } = useAccion()
  const peticion = useMemo(() => leerPeticion(search), [search])
  const cliente = useApi<{ nombre: string }>(peticion && `/sso/cliente?${new URLSearchParams({ client_id: peticion.client_id, redirect_uri: peticion.redirect_uri })}`)
  const valida = !!cliente.datos

  // Sin sesión, o si caduca o se cierra estando aquí, se entra y se vuelve a esta misma petición
  useEffect(() => {
    if (!valida) return
    if (usuario) olvidarPendiente()
    else { guardarPendiente(search); nav('/auth/login', { replace: true }) }
  }, [valida, usuario, search, nav])

  if (!peticion || cliente.error?.status === 400) return <Lamina t="No se puede continuar">
    <Aviso>{cliente.error?.texto ?? 'Este enlace no es válido. Vuelve a la web de la que venías e inténtalo de nuevo.'}</Aviso>
    <Link className="btn w" to="/">Ir a PiarApp</Link>
  </Lamina>
  return <Lamina t={cliente.datos ? `Entrar en ${cliente.datos.nombre}` : 'Entrar con PiarApp'}>
    <Carga de={cliente} n={1}>{({ nombre }) => !usuario ? <Huesos n={1} /> : <>
      <p style={{ marginBottom: 18 }}>{nombre} sabrá tu nombre y tu rol en cada club. No verá tu contraseña ni tu email.</p>
      <div className="list">
        <button type="button" className="btn a w" disabled={ocupado} onClick={() => hacer(async () => {
          const { destino } = await api.post<{ destino: string }>('/sso/autorizar', peticion)
          location.assign(destino)
        })}>Continuar como {usuario.nombre_completo}</button>
        <button type="button" className="btn o w" disabled={ocupado} onClick={salir}>Usar otra cuenta</button>
        <button type="button" className="btn o w" disabled={ocupado} onClick={() => location.assign(destinoAlCancelar(peticion))}>Cancelar</button>
      </div>
    </>}</Carga>
  </Lamina>
}
