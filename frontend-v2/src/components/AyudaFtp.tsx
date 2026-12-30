import { Copy } from 'lucide-react'
import { comandos } from '../lib/camaras'
import type { DatosFtp } from '../lib/types'
import { Aviso, Hoja, useUI } from './ui'

/** Qué escribir en la cámara y, a un superadministrador, qué ejecutar en el servidor. PiarApp no ejecuta nada (ORI-17, ORI-18). */
export function AyudaFtp({ numero, ftp, jefe, cerrar }: { numero: number; ftp: DatosFtp; jefe: boolean; cerrar: () => void }) {
  const { di } = useUI()
  const copiar = async (texto: string) => {
    // Sin https, o sin permiso, el navegador no deja copiar
    try { await navigator.clipboard.writeText(texto); di('Comando copiado') } catch { di('No se ha podido copiar. Toca el comando para seleccionarlo y cópialo a mano.') }
  }
  return <Hoja t={`Cámara ${numero} por FTP`} cerrar={cerrar}>
    <h3 style={{ margin: '0 0 8px' }}>En la cámara</h3>
    <dl className="datos">
      <dt>Servidor</dt><dd>{ftp.servidor ?? 'Sin configurar'}</dd>
      <dt>Puerto</dt><dd>{ftp.puerto}</dd>
      <dt>Tipo</dt><dd>FTP, sin cifrar</dd>
      <dt>Modo</dt><dd>Pasivo</dd>
      <dt>Usuario</dt><dd>{ftp.usuario}</dd>
      <dt>Carpeta</dt><dd>{ftp.carpeta}</dd>
      <dt>Intervalo</dt><dd>Una foto cada 60 segundos</dd>
    </dl>
    {!ftp.servidor && <Aviso>Falta la dirección del servidor FTP. {jefe ? 'Escribe FTP_IP_PUBLICA en el archivo .env del servidor y reinicia el backend.' : 'Pídela a un superadministrador.'}</Aviso>}
    {!jefe ? <p className="mute">La contraseña se crea en el servidor: pídela a un superadministrador.</p> : <>
      <h3 style={{ margin: '20px 0 4px' }}>En el servidor</h3>
      <p className="mute" style={{ marginBottom: 14 }}>Entra por SSH y ve a la carpeta de PiarApp. PiarApp no ejecuta estos comandos ni conoce la contraseña.</p>
      <div className="g14">{comandos(numero).map(c => <div key={c.orden} className="g8">
        <div><b>{c.para}</b>{c.detalle && <p className="mute sm">{c.detalle}</p>}</div>
        <code className="orden">{c.orden}</code>
        <button type="button" className="btn o" aria-label={`Copiar: ${c.para}`} onClick={() => copiar(c.orden)}><Copy size={18} />Copiar</button>
      </div>)}</div>
    </>}
  </Hoja>
}
