import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, sesion } from './api'
import type { Sesion, Usuario } from './types'

interface Auth {
  usuario: Usuario | null
  entrar: (s: Sesion) => void
  salir: () => void
  actualizar: (u: Usuario) => void
}
const Ctx = createContext<Auth | null>(null)

function guardado(): Usuario | null {
  if (!sesion.token()) return null
  try { return JSON.parse(localStorage.getItem('user') ?? 'null') } catch { return null }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(guardado)

  const actualizar = useCallback((u: Usuario) => { setUsuario(u); localStorage.setItem('user', JSON.stringify(u)) }, [])
  const salir = useCallback(() => { sesion.borrar(); localStorage.removeItem('piar_club'); setUsuario(null) }, [])
  const entrar = useCallback((s: Sesion) => {
    localStorage.setItem('access_token', s.tokens.access_token)
    localStorage.setItem('refresh_token', s.tokens.refresh_token)
    actualizar(s.usuario)
  }, [actualizar])

  useEffect(() => {
    const caducada = () => setUsuario(null)
    window.addEventListener('sesion-caducada', caducada)
    if (sesion.token()) api.get<Usuario>('/auth/usuarios/me').then(actualizar).catch(() => {})
    return () => window.removeEventListener('sesion-caducada', caducada)
  }, [actualizar])

  const valor = useMemo(() => ({ usuario, entrar, salir, actualizar }), [usuario, entrar, salir, actualizar])
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>
}

export function useAuth() {
  const c = useContext(Ctx)
  if (!c) throw new Error('useAuth necesita AuthProvider')
  return c
}
/** Solo para pantallas que ya están detrás del acceso. */
export function useUsuario() { return useAuth().usuario as Usuario }
