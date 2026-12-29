"""Esquemas para Club"""
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal, Optional
from datetime import datetime


class UsuarioBasicoResponse(BaseModel):
    """Response básico de Usuario"""
    id: int
    email: str
    nombre_completo: str

    model_config = ConfigDict(from_attributes=True)


class ClubCreate(BaseModel):
    """Crear nuevo club"""
    nombre: str = Field(..., min_length=3, max_length=100)
    slug: str = Field(..., min_length=3, max_length=50)
    descripcion: Optional[str] = Field(None, max_length=500)


class ClubUpdate(BaseModel):
    """Actualizar club"""
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    logo_url: Optional[str] = None
    color_primario: Optional[str] = None
    color_secundario: Optional[str] = None
    color_acento: Optional[str] = None
    pais: Optional[str] = None
    region: Optional[str] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    email_contacto: Optional[str] = None
    telefono: Optional[str] = None
    sitio_web: Optional[str] = None
    rtsp_url: Optional[str] = None
    ayuda_documentacion_md: Optional[str] = None


class ClubResponse(BaseModel):
    """Respuesta de club"""
    id: int
    nombre: str
    slug: str
    descripcion: Optional[str] = None
    logo_url: Optional[str] = None
    color_primario: Optional[str] = None
    color_secundario: Optional[str] = None
    color_acento: Optional[str] = None
    pais: Optional[str] = None
    region: Optional[str] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    email_contacto: Optional[str] = None
    telefono: Optional[str] = None
    sitio_web: Optional[str] = None
    rtsp_url: Optional[str] = None
    ayuda_documentacion_md: Optional[str] = None
    fecha_creacion: datetime

    model_config = ConfigDict(from_attributes=True)


# Los únicos roles que existen en un club
RolClub = Literal["administrador", "socio"]


class MiembroClubCreate(BaseModel):
    """Crear miembro del club"""
    usuario_id: int
    rol: RolClub = "socio"


class MiembroRolUpdate(BaseModel):
    """Actualizar rol de miembro"""
    rol: RolClub


class InvitarMiembrosRequest(BaseModel):
    """Invitar a una o varias personas"""
    email: str = ""  # Varios, separados por comas
    rol: RolClub = "socio"


class MiembroEstadoUpdate(BaseModel):
    """Actualizar estado de miembro"""
    estado: str = Field(..., min_length=3, max_length=20)


class MiembroClubResponse(BaseModel):
    """Respuesta de miembro del club"""
    id: int
    usuario_id: int
    club_id: int
    rol: str
    estado: str
    fecha_aprobacion: Optional[datetime] = None
    usuario: Optional[UsuarioBasicoResponse] = None

    model_config = ConfigDict(from_attributes=True)


class InvitacionClubResponse(BaseModel):
    """Respuesta de invitación al club"""
    email: str
    rol: str
    estado: str
    fecha_creacion: datetime
    fecha_vencimiento: datetime

    model_config = ConfigDict(from_attributes=True)
