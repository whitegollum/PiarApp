import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, textoError } from './api'

/** Carga una ruta de la API. Con ruta null no pide nada. */
export function useApi<T>(ruta: string | null) {
  const [datos, setDatos] = useState<T | null>(null)
  const [error, setError] = useState<{ texto: string; status: number } | null>(null)
  const [cargando, setCargando] = useState(ruta !== null)
  const actual = useRef(0)

  const recargar = useCallback(async () => {
    if (ruta === null) { setCargando(false); return }
    const n = ++actual.current
    try {
      const d = await api.get<T>(ruta)
      if (n === actual.current) { setDatos(d); setError(null) }
    } catch (e) {
      if (n === actual.current) setError({ texto: textoError(e), status: e instanceof ApiError ? e.status : 0 })
    } finally {
      if (n === actual.current) setCargando(false)
    }
  }, [ruta])

  useEffect(() => {
    setDatos(null); setError(null); setCargando(ruta !== null)
    recargar()
    return () => { actual.current++ }
  }, [ruta, recargar])

  return { datos, setDatos, error, cargando, recargar }
}

/** Repite una función mientras la pestaña está visible, y al volver a ella. */
export function useSondeo(fn: () => void, ms: number, activo = true) {
  const ref = useRef(fn)
  ref.current = fn
  useEffect(() => {
    if (!activo) return
    const tic = () => { if (!document.hidden) ref.current() }
    const id = setInterval(tic, ms)
    document.addEventListener('visibilitychange', tic)
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', tic) }
  }, [ms, activo])
}
