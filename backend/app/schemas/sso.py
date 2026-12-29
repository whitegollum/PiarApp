"""Contrato con Robots (docs/especificaciones/peticion-piarapp.md). Quitar o renombrar
campos exige acordar una versión nueva con ese proyecto."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ClienteResponse(BaseModel):
    nombre: str


class AutorizarRequest(BaseModel):
    client_id: str
    redirect_uri: str
    state: str = Field(..., min_length=1, max_length=1024)
    # SHA-256 en base64url sin relleno: siempre 43 caracteres
    code_challenge: str = Field(..., pattern=r"^[A-Za-z0-9_-]{43}$")
    code_challenge_method: str


class AutorizarResponse(BaseModel):
    destino: str


class CanjeRequest(BaseModel):
    """Sin límites a propósito: un valor raro tiene que dar el mismo 400 que cualquier otro fallo."""
    grant_type: str
    code: str
    redirect_uri: str
    code_verifier: str


class PertenenciaResponse(BaseModel):
    club_id: int
    rol: str


class IdentidadResponse(BaseModel):
    usuario_id: int
    activo: Literal[True] = True
    nombre: str
    es_superadmin: bool
    clubes: List[PertenenciaResponse]


class IdentidadInactivaResponse(BaseModel):
    usuario_id: int
    activo: Literal[False] = False


class ClubPublicoResponse(BaseModel):
    club_id: int
    nombre: str
    logo_url: Optional[str]
