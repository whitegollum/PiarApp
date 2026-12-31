/**
 * Servicio de Canales - Coordinación de frecuencias de vuelo
 */
import { APIService } from './api'

export type Tecnologia = 'analogico' | 'digital'

export interface CanalUsuario {
  usuario_id: number
  nombre: string
  en_vuelo: boolean
  es_invitado: boolean
  sub_canal: string | null
  /** Nulo si entró con una versión anterior de la aplicación */
  tecnologia: Tecnologia | null
}

export interface CanalEstado {
  canal_numero: number
  usuarios: CanalUsuario[]
  en_vuelo: boolean
  piloto_volando: string | null
}

export interface CanalesPanel {
  canales: CanalEstado[]
}

export const CanalesService = {
  obtenerPanel: (clubId: number): Promise<CanalesPanel> =>
    APIService.get<CanalesPanel>(`/clubes/${clubId}/canales`),

  ocuparCanal: (clubId: number, canalNumero: number, subCanal: string | null, tecnologia: Tecnologia): Promise<CanalesPanel> =>
    APIService.post<CanalesPanel>(
      `/clubes/${clubId}/canales/${canalNumero}/ocupar`,
      { sub_canal: subCanal, tecnologia },
    ),

  cambiarTecnologia: (clubId: number, tecnologia: Tecnologia): Promise<CanalesPanel> =>
    APIService.post<CanalesPanel>(`/clubes/${clubId}/canales/tecnologia`, { tecnologia }),

  liberarCanal: (clubId: number, canalNumero: number): Promise<CanalesPanel> =>
    APIService.post<CanalesPanel>(`/clubes/${clubId}/canales/${canalNumero}/liberar`),

  toggleVuelo: (clubId: number, canalNumero: number): Promise<CanalesPanel> =>
    APIService.post<CanalesPanel>(`/clubes/${clubId}/canales/${canalNumero}/vuelo`),
}
