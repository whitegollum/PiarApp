export interface Usuario {
  id: number; email: string; nombre_completo: string; es_superadmin?: boolean; email_verificado?: boolean
  fecha_creacion?: string; notifications_enabled?: boolean; email_digest?: string
}
export interface Sesion { usuario: Usuario; tokens: { access_token: string; refresh_token: string } }
export interface Persona { id: number; nombre_completo: string; email: string }
export interface Club {
  id: number; nombre: string; slug: string; descripcion?: string | null; logo_url?: string | null
  color_primario?: string | null; color_secundario?: string | null; color_acento?: string | null
  pais?: string | null; region?: string | null; latitud?: number | null; longitud?: number | null
  email_contacto?: string | null; telefono?: string | null; sitio_web?: string | null; rtsp_url?: string | null
  ayuda_documentacion_md?: string | null; fecha_creacion: string
}
export interface InvitacionPendiente { id: number; club_id: number; club?: { nombre: string }; rol: string; token: string; fecha_vencimiento: string }
export interface Miembro { id: number; usuario_id: number; rol: string; estado: string; usuario?: Persona | null }
/** Los datos personales solo llegan al titular y a los administradores. */
export interface Socio {
  id: number; club_id: number; usuario_id: number; nombre: string; email?: string | null; telefono?: string | null
  fecha_nacimiento?: string | null; direccion?: string | null; especialidades?: string[] | null; tiene_foto: boolean
}
export interface Noticia {
  id: number; titulo: string; contenido: string; categoria?: string | null; imagen_url?: string | null; autor_id: number
  autor?: Persona | null; estado: string; visible_para: string; permite_comentarios: boolean; comentarios_count?: number; fecha_creacion: string
}
export interface Comentario { id: number; autor_id: number; contenido: string; fecha_creacion: string; autor?: Persona | null }
export interface Evento {
  id: number; nombre: string; descripcion: string; tipo?: string | null; fecha_inicio: string; fecha_fin?: string | null
  hora_inicio?: string | null; hora_fin?: string | null; ubicacion?: string | null; estado: string; aforo_maximo?: number | null
  requisitos?: { notas?: string } | null; imagen_url?: string | null; inscritos_count: number
}
export interface Asistencia { id: number; usuario_id: number; estado: 'inscrito' | 'lista_espera' | 'cancelado'; usuario?: Persona | null }
export interface Producto {
  id: number; nombre: string; descripcion?: string | null; categoria?: string | null; url_afiliacion: string; codigo_afiliacion?: string | null
  proveedor?: string | null; imagen_url?: string | null; precio_referencia?: string | null; activo: boolean; orden: number; destacado: boolean; clicks: number
}
export interface Tarea {
  id: number; titulo: string; descripcion?: string | null; puntos: number; categoria?: string | null; prioridad: string; fecha_limite?: string | null
  max_participantes?: number | null; estado: string; motivo_rechazo?: string | null; num_participantes: number
  participantes: { id: number; usuario_id: number; puntos_otorgados: boolean; nombre_usuario?: string | null }[]
}
export interface PuestoRanking { usuario_id: number; nombre: string; puntos_totales: number; posicion: number }
export interface Premio { id: number; nombre: string; descripcion?: string | null; posicion: number; nombre_usuario?: string | null; confirmado: boolean }
export interface Periodo { id: number; nombre: string; fecha_inicio: string; fecha_fin: string; tipo: string; estado: string; premios: Premio[] }
export interface Reciente { tipo: 'noticia' | 'evento' | 'producto'; id: number; titulo: string; fecha: string }
export type Origen = 'desactivada' | 'ftp' | 'http'
/** Lo que hay que escribir en la cámara. La contraseña no la conoce PiarApp. */
export interface DatosFtp { servidor: string | null; puerto: number; usuario: string; carpeta: string }
export interface CamaraConfig {
  numero: number; nombre: string; origen: Origen; ultima_imagen_en: string | null; tiene_url: boolean; servidor: string | null
  recogida_intento_en: string | null; recogida_error: string | null; ftp: DatosFtp
}
export interface CamaraLibre { numero: number; fotos_esperando: number; ftp: DatosFtp }
export interface CamarasConfig { ahora: string; zona_horaria: string; camaras: CamaraConfig[]; libres: CamaraLibre[] }
export type VistaWebcam = 'reciente' | 'dia' | 'mes' | 'anio'
export interface Webcam { numero: number; nombre: string; ultima_imagen_en: string | null }
export interface Webcams { ahora: string; zona_horaria: string; camaras: Webcam[] }
export interface PruebaRecogida { valida: boolean; bytes: number | null; motivo: string | null }
export interface Codigo { codigo: string; descripcion?: string | null; fecha_creacion: string }
export interface Documentacion {
  rc_numero?: string | null; rc_fecha_vencimiento?: string | null; rc_tiene_archivo: boolean
  carnet_numero?: string | null; carnet_fecha_vencimiento?: string | null; carnet_tiene_archivo: boolean
}
/** La API guarda aquí tanto alertas de documentos como avisos de puntos recibidos. */
export interface Alerta { id: number; tipo: string; usuario_id: number; severidad: string; titulo: string; descripcion?: string | null; usuario?: { nombre: string } | null }
/** De la señal de vídeo. Nulo es que no se sabe: entró con una versión anterior de la aplicación. */
export type Tecnologia = 'analogico' | 'digital'
export interface CanalUsuario { usuario_id: number; nombre: string; en_vuelo: boolean; es_invitado: boolean; sub_canal: string | null; tecnologia: Tecnologia | null }
export interface CanalEstado { canal_numero: number; usuarios: CanalUsuario[]; en_vuelo: boolean; piloto_volando: string | null }
export interface CanalesPanel { canales: CanalEstado[] }
export interface PanelInvitado extends CanalesPanel { mi_canal: number | null; mi_sub_canal: string | null; en_vuelo: boolean; mi_nombre: string }
export interface SesionInvitado { token: string; club_id: number; nombre: string }
export interface MensajeChat { id: number; role: 'user' | 'assistant' | 'tool'; content: string }
export interface SesionChat { id: number; title: string | null; updated_at: string }
export const esDeDocumentos = (a: Alerta) => a.tipo.startsWith('documento')
