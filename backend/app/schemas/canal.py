"""Schemas de Canales"""
from pydantic import BaseModel
from typing import Literal, Optional

Tecnologia = Literal["analogico", "digital"]


class CanalUsuario(BaseModel):
    """Usuario (socio o invitado) en un canal"""
    usuario_id: int  # 0 para invitados
    nombre: str
    en_vuelo: bool
    es_invitado: bool = False
    sub_canal: Optional[str] = None
    tecnologia: Optional[Tecnologia] = None  # None: no se sabe


class OcuparCanalRequest(BaseModel):
    """Body opcional al ocupar un canal: subfrecuencia ('O4-5'/'O4-6') y tecnología"""
    sub_canal: Optional[str] = None
    tecnologia: Optional[Tecnologia] = None


class TecnologiaRequest(BaseModel):
    """Cambio de gafas estando en un canal"""
    tecnologia: Tecnologia


class CanalEstado(BaseModel):
    """Estado completo de un canal"""
    canal_numero: int
    usuarios: list[CanalUsuario]
    en_vuelo: bool  # True si alguien está volando
    piloto_volando: Optional[str] = None  # Nombre del piloto en vuelo


class CanalesPanel(BaseModel):
    """Estado completo del panel de canales"""
    canales: list[CanalEstado]
