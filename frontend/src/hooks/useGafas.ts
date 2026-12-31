import { useState } from 'react'
import { FpvSystem, gafasGuardadas } from '../utils/fpvSystems'

/** Se guarda en el dispositivo. Nulo si aún no se ha elegido. La clave antigua se conserva para poder volver atrás. */
export function useGafas() {
  const [gafas, setGafas] = useState(() =>
    gafasGuardadas(localStorage.getItem('piar_gafas'), localStorage.getItem('piar_fpv_system'))
  )
  const elegir = (sistema: FpvSystem) => {
    setGafas(sistema)
    localStorage.setItem('piar_gafas', sistema)
  }
  return [gafas, elegir] as const
}
