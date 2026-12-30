"""Schemas de Cámaras"""
from datetime import datetime
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints

Origen = Literal["desactivada", "ftp", "http"]
Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class WebcamResponse(BaseModel):
    """Lo que ve un socio. Nada de la recogida."""
    numero: int
    nombre: str
    ultima_imagen_en: Optional[datetime] = None


class WebcamsResponse(BaseModel):
    ahora: datetime  # del servidor: el reloj de un móvil puede ir mal
    zona_horaria: str
    camaras: list[WebcamResponse]


class FtpResponse(BaseModel):
    """Lo que hay que escribir en la cámara, sin la contraseña."""
    servidor: Optional[str] = None  # sin FTP_IP_PUBLICA no se sabe
    puerto: int
    usuario: str
    carpeta: str


class CamaraResponse(BaseModel):
    """Configuración de una cámara, para el administrador. De la dirección solo sale el servidor."""
    numero: int
    nombre: str
    origen: Origen
    ultima_imagen_en: Optional[datetime] = None
    tiene_url: bool
    servidor: Optional[str] = None
    recogida_intento_en: Optional[datetime] = None
    recogida_error: Optional[str] = None
    ftp: FtpResponse


class LibreResponse(BaseModel):
    """Un número sin club."""
    numero: int
    fotos_esperando: int
    ftp: FtpResponse


class CamarasResponse(BaseModel):
    ahora: datetime  # del servidor: el reloj de un móvil puede ir mal
    zona_horaria: str
    camaras: list[CamaraResponse]
    libres: list[LibreResponse]  # vacía para quien no es superadministrador


class CamaraCreate(BaseModel):
    numero: int = Field(ge=1, le=2)
    nombre: Nombre
    origen: Origen
    url: Optional[str] = None


class CamaraUpdate(BaseModel):
    """Lo que no se envía se conserva. Una dirección vacía la borra."""
    nombre: Optional[Nombre] = None
    origen: Optional[Origen] = None
    url: Optional[str] = None


class PruebaRequest(BaseModel):
    """Sin URL se prueba la guardada."""
    url: Optional[str] = None


class PruebaResponse(BaseModel):
    valida: bool
    bytes: Optional[int] = None
    motivo: Optional[str] = None
