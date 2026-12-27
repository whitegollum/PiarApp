import { useRef, useState } from 'react'
import { Camera } from 'lucide-react'
import { api } from '../lib/api'
import { soloFecha } from '../lib/fechas'
import type { Socio } from '../lib/types'
import { Formulario, nulo } from './Formulario'
import { olvidarFoto, Retrato } from './Pig'
import { Hoja, useAccion, useUI } from './ui'

/** Ficha de socio de una persona en un club: la edita ella misma o un administrador. */
export function HojaFicha({ clubId, uid, nombre, email, socio, cerrar, hecho }: { clubId: number; uid: number; nombre: string; email: string; socio?: Socio; cerrar: () => void; hecho: () => Promise<unknown> }) {
  const { di } = useUI()
  const { hacer, ocupado } = useAccion()
  const [version, setVersion] = useState(0)
  const [foto, setFoto] = useState(!!socio?.tiene_foto)
  const inp = useRef<HTMLInputElement>(null)
  const subir = (f?: File) => f && socio && hacer(async () => {
    const d = new FormData()
    d.append('file', f)
    await api.post(`/socios/${socio.id}/foto`, d)
    olvidarFoto(socio.id); setFoto(true); setVersion(v => v + 1)
    await hecho()
  }, 'Foto actualizada')
  return <Hoja t={socio ? 'Ficha de socio' : 'Crear ficha de socio'} cerrar={cerrar}>
    {socio && <div className="foot" style={{ justifyContent: 'start', marginBottom: 18 }}><span className="ava" style={{ width: 84, height: 84 }}><Retrato key={version} uid={uid} socioId={foto ? socio.id : undefined} /></span>
      <button type="button" className="btn" disabled={ocupado} onClick={() => inp.current?.click()}><Camera size={20} />{foto ? 'Cambiar foto' : 'Subir foto'}</button><input ref={inp} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={e => subir(e.target.files?.[0])} /></div>}
    <Formulario boton="Guardar" inicial={socio ? { ...socio, fecha_nacimiento: soloFecha(socio.fecha_nacimiento), especialidades: socio.especialidades?.join(', ') } : { nombre, email }}
      campos={[{ k: 'nombre', l: 'Nombre', req: true, auto: 'name' }, { k: 'email', l: 'Email', t: 'email', req: true }, { k: 'telefono', l: 'Teléfono', t: 'tel' }, { k: 'fecha_nacimiento', l: 'Fecha de nacimiento', t: 'date' }, { k: 'direccion', l: 'Dirección' }, { k: 'especialidades', l: 'Especialidades', ayuda: 'Separadas por comas: FPV, ala fija…' }]}
      enviar={async v => {
        const d = { nombre: v.nombre, email: v.email, telefono: nulo(v.telefono), fecha_nacimiento: v.fecha_nacimiento ? `${v.fecha_nacimiento}T00:00:00` : null, direccion: nulo(v.direccion), especialidades: String(v.especialidades ?? '').split(',').map(s => s.trim()).filter(Boolean) }
        await (socio ? api.put(`/socios/${socio.id}`, d) : api.post('/socios/', { ...d, club_id: clubId, usuario_id: uid }))
        await hecho(); di('Ficha guardada'); cerrar()
      }} />
  </Hoja>
}
