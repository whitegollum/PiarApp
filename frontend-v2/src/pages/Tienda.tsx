import { useState } from 'react'
import { Pencil, Plus, Settings, ShoppingBag, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { affiliateUrl } from '../lib/affiliate'
import { useApi } from '../lib/hooks'
import type { Producto } from '../lib/types'
import { useClub } from '../components/Club'
import { Campo, Formulario, nulo } from '../components/Formulario'
import { Carga, Chips, Head, Hoja, Redondo, useAccion, useUI, Vacio } from '../components/ui'

type Lista = { productos: Producto[]; total: number }
const COLORES = ['#58c7ff', '#ffd34d', '#ff9ccb', '#7ce3b4', '#b9a4ff', '#ff8a5c']
const orden = (a: Producto, b: Producto) => Number(b.destacado) - Number(a.destacado) || a.orden - b.orden
const Foto = ({ p }: { p: Producto }) => p.imagen_url ? <img src={p.imagen_url} alt="" loading="lazy" /> : <span style={{ background: COLORES[p.id % 6], color: '#1b1230', display: 'grid', placeItems: 'center', width: '100%', height: '100%' }}><ShoppingBag className="ico" strokeWidth={1.4} /></span>

export default function Tienda() {
  const { ruta, base, admin } = useClub()
  const [cat, setCat] = useState('Todo')
  const ps = useApi<Lista>(`${ruta}/productos?solo_activos=true`)
  return <section className="card"><Head t="Tienda" volver={`${base}/mas`}>{admin && <Redondo i={Settings} l="Gestionar productos" to={`${base}/productos/admin`} />}</Head>
    <Carga de={ps}>{({ productos }) => {
      const cats = [...new Set(productos.map(p => p.categoria).filter(Boolean))] as string[]
      if (!productos.length) return <Vacio>Todavía no hay productos recomendados.</Vacio>
      return <>{cats.length > 1 && <Chips v={cat} on={setCat} o={['Todo', ...cats].map(c => [c, c])} />}
        <div className="grid">{productos.filter(p => cat === 'Todo' || p.categoria === cat).sort(orden).map(p => <a className="tile" key={p.id} href={affiliateUrl(p.url_afiliacion)} target="_blank" rel="noopener noreferrer sponsored" onClick={() => { api.post(`${ruta}/productos/${p.id}/click`, {}).catch(() => {}) }}>
          <span className="pic"><Foto p={p} /></span>{p.destacado && <span className="badge tag" style={{ background: '#1b1230' }}>Destacado</span>}<b>{p.nombre}</b><span className="mute sm num">{[p.precio_referencia, p.proveedor].filter(Boolean).join(' · ')}</span></a>)}</div>
        <p className="mute sm mt">Son enlaces de afiliación: la compra se hace en la tienda externa.</p></>
    }}</Carga></section>
}

const CAMPOS: Campo[] = [
  { k: 'nombre', l: 'Nombre', req: true, largo: [1, 255] }, { k: 'url_afiliacion', l: 'Enlace de compra', t: 'url', req: true, ph: 'https://' },
  { k: 'precio_referencia', l: 'Precio', ph: '89,90 €', medio: true, largo: [0, 50] }, { k: 'proveedor', l: 'Tienda', ph: 'Amazon', medio: true, largo: [0, 100] },
  { k: 'categoria', l: 'Categoría', medio: true, largo: [0, 100] }, { k: 'codigo_afiliacion', l: 'Código', medio: true, largo: [0, 100] },
  { k: 'descripcion', l: 'Descripción', t: 'area', filas: 3 }, { k: 'imagen_url', l: 'Imagen', t: 'imagen' },
  { k: 'orden', l: 'Orden', t: 'number', req: true, min: 0, ayuda: 'Los números más bajos salen antes' }, { k: 'activo', l: 'Visible en la tienda', t: 'si' }, { k: 'destacado', l: 'Destacado', t: 'si' },
]

/** Misma regla que aplica el backend, avisando antes de enviar. */
function validaAliexpress(url: string) {
  const { hostname } = new URL(url)
  if (hostname.startsWith('s.click.')) throw new Error('No valen los enlaces de afiliación de otros (s.click.aliexpress.com). Pega el enlace directo del producto.')
  if (!/(^|\.)aliexpress\.com$/.test(hostname)) throw new Error('Si la tienda es AliExpress, el enlace tiene que ser de aliexpress.com.')
}

export function TiendaAdmin() {
  const { ruta, base } = useClub()
  const { pregunta, di } = useUI()
  const { hacer, ocupado } = useAccion()
  const [ed, setEd] = useState<Producto | 'nuevo' | null>(null)
  const ps = useApi<Lista>(`${ruta}/productos?solo_activos=false`)
  const p = ed && ed !== 'nuevo' ? ed : null
  return <section className="card"><Head t="Gestionar tienda" volver={`${base}/productos`}><Redondo p i={Plus} l="Añadir producto" on={() => setEd('nuevo')} /></Head>
    <Carga de={ps}>{({ productos }) => productos.length ? <div className="list d2">{[...productos].sort((a, b) => a.orden - b.orden).map(x => <div className="item" key={x.id}><span className="thumb"><Foto p={x} /></span><span className="t"><h3>{x.nombre}</h3><p className="num">{x.clicks} {x.clicks === 1 ? 'visita' : 'visitas'}{!x.activo && ' · oculto'}{x.destacado && ' · destacado'}</p></span><Redondo i={Pencil} l={`Editar ${x.nombre}`} on={() => setEd(x)} /></div>)}</div> : <Vacio>Añade el primer producto con el botón +.</Vacio>}</Carga>
    {ed && <Hoja t={p ? 'Editar producto' : 'Añadir producto'} cerrar={() => setEd(null)}><Formulario campos={CAMPOS} inicial={p ? { ...p } : { activo: true, destacado: false, orden: 0 }} boton="Guardar" enviar={async v => {
      if (/aliexpress/i.test(v.proveedor ?? '')) validaAliexpress(v.url_afiliacion)
      const datos = { ...Object.fromEntries(CAMPOS.map(c => [c.k, nulo(v[c.k]) ?? null])), orden: Number(v.orden), activo: !!v.activo, destacado: !!v.destacado }
      await (p ? api.put(`${ruta}/productos/${p.id}`, datos) : api.post(`${ruta}/productos`, datos))
      await ps.recargar(); setEd(null); di('Producto guardado')
    }}>{p && <button type="button" className="btn r w" disabled={ocupado} onClick={async () => { if (await pregunta(`Se borrará «${p.nombre}».`, 'Eliminar') && await hacer(async () => { await api.del(`${ruta}/productos/${p.id}`); await ps.recargar() }, 'Producto eliminado')) setEd(null) }}><Trash2 size={20} />Eliminar producto</button>}</Formulario></Hoja>}
  </section>
}
