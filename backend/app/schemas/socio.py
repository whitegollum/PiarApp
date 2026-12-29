from typing import Annotated, Optional, List, Any
from datetime import datetime
from pydantic import BaseModel, BeforeValidator, EmailStr, ConfigDict


def _fecha_sin_hora(value: Any) -> Any:
    """Los <input type="date"> envían 'AAAA-MM-DD', que datetime no acepta."""
    if isinstance(value, str) and len(value) == 10:
        return f"{value}T00:00:00"
    return value


FechaNacimiento = Annotated[datetime, BeforeValidator(_fecha_sin_hora)]

class SocioBase(BaseModel):
    """Esquema base para datos de socio"""
    nombre: str
    email: EmailStr
    telefono: Optional[str] = None
    fecha_nacimiento: Optional[FechaNacimiento] = None
    direccion: Optional[str] = None
    especialidades: Optional[List[str]] = []
    estado: Optional[str] = "activo"

class SocioCreate(SocioBase):
    """Esquema para crear un nuevo socio"""
    club_id: int
    usuario_id: int

class SocioUpdate(BaseModel):
    """Esquema para actualizar datos de socio"""
    nombre: Optional[str] = None
    email: Optional[EmailStr] = None
    telefono: Optional[str] = None
    fecha_nacimiento: Optional[FechaNacimiento] = None
    direccion: Optional[str] = None
    especialidades: Optional[List[str]] = None
    estado: Optional[str] = None

class SocioResponse(SocioBase):
    """Esquema para respuesta de datos de socio"""
    # Los datos personales llegan vacíos a quien no es el titular ni administrador
    email: Optional[EmailStr] = None
    id: int
    club_id: int
    usuario_id: int
    fecha_alta: Optional[datetime] = None
    foto_carnet_fecha_subida: Optional[datetime] = None
    tiene_foto: bool = False

    model_config = ConfigDict(from_attributes=True)
