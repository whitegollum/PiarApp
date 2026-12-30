"""Schemas de Cámaras"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class WebcamResponse(BaseModel):
    """Lo que ve un socio. Nada de la recogida."""
    numero: int
    nombre: str
    ultima_imagen_en: Optional[datetime] = None


class WebcamsResponse(BaseModel):
    ahora: datetime  # del servidor: el reloj de un móvil puede ir mal
    zona_horaria: str
    camaras: list[WebcamResponse]


class RecogidaResponse(BaseModel):
    """Configuración de la recogida por URL. De la URL solo sale el servidor."""
    numero: int
    nombre: str
    tiene_url: bool
    servidor: Optional[str] = None
    recogida_activa: bool
    recogida_intento_en: Optional[datetime] = None
    recogida_error: Optional[str] = None


class RecogidaUpdate(BaseModel):
    """Lo que no se envía se conserva. Una URL vacía la borra."""
    url: Optional[str] = None
    activa: Optional[bool] = None


class PruebaRequest(BaseModel):
    """Sin URL se prueba la guardada."""
    url: Optional[str] = None


class PruebaResponse(BaseModel):
    valida: bool
    bytes: Optional[int] = None
    motivo: Optional[str] = None
