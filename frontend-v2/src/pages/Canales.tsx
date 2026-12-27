import { useState } from 'react'
import { Copy, QrCode } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { useUsuario } from '../lib/auth'
import { useApi } from '../lib/hooks'
import { useClub } from '../components/Club'
import { PanelCanales } from '../components/PanelCanales'
import { Ava } from '../components/Pig'
import { Carga, Hoja, Redondo, useUI } from '../components/ui'

export function HojaQR({ cerrar }: { cerrar: () => void }) {
  const { ruta } = useClub()
  const { di } = useUI()
  const qr = useApi<{ token_qr: string }>(`${ruta}/qr-invitado`)
  return <Hoja t="Invita a un piloto" cerrar={cerrar}><Carga de={qr} n={1}>{q => {
    // El enlace apunta a esta misma web, no a la URL que tenga configurada el servidor
    const url = `${location.origin}/invitado/${q.token_qr}`
    return <><div className="qr"><QRCodeSVG value={url} size={194} level="M" /></div><p className="c mute">Al escanearlo podrá elegir canal y volar sin tener cuenta.</p>
      <button type="button" className="btn w mt" onClick={() => navigator.clipboard?.writeText(url).then(() => di('Enlace copiado'), () => di('No se ha podido copiar'))}><Copy size={20} />Copiar enlace</button></>
  }}</Carga></Hoja>
}

export default function Canales() {
  const c = useClub()
  const yo = useUsuario()
  const [qr, setQr] = useState(false)
  return <><PanelCanales {...c} retrato={<Ava uid={yo.id} socioId={fotoDe(c.socioDe(yo.id))} />} extra={<Redondo i={QrCode} l="Invitar con QR" on={() => setQr(true)} />} />{qr && <HojaQR cerrar={() => setQr(false)} />}</>
}
export const fotoDe = (s?: { id: number; tiene_foto: boolean }) => (s?.tiene_foto ? s.id : undefined)
