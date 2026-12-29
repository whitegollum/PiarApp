"""Entrar en Robots con la cuenta de PiarApp"""
from typing import List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.dependencies import get_current_user
from app.models.usuario import Usuario
from app.schemas.sso import (
    AutorizarRequest, AutorizarResponse, CanjeRequest, ClienteResponse, ClubPublicoResponse,
    IdentidadInactivaResponse, IdentidadResponse
)
from app.services.sso_service import SsoService


def sin_cache(response: Response) -> None:
    """Llevan códigos e identidades: ningún intermediario debe guardarlas."""
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(dependencies=[Depends(sin_cache)])


def requiere_robots(credenciales: Optional[HTTPBasicCredentials] = Depends(HTTPBasic(auto_error=False))) -> None:
    """Solo el servidor de Robots, con su secreto."""
    SsoService.exigir_configurado()
    if not credenciales or not SsoService.credenciales_validas(credenciales.username, credenciales.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales no válidas",
            headers={"WWW-Authenticate": "Basic"},
        )


# ==================== PARA LA PANTALLA /autorizar ====================

@router.get("/cliente", response_model=ClienteResponse)
def comprobar_cliente(client_id: str, redirect_uri: str):
    return ClienteResponse(nombre=SsoService.validar_cliente(client_id, redirect_uri))


@router.post("/autorizar", response_model=AutorizarResponse)
def autorizar(
    datos: AutorizarRequest,
    current_user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return AutorizarResponse(destino=SsoService.autorizar(db, current_user, datos))


# ==================== PARA EL SERVIDOR DE ROBOTS ====================

@router.post("/token", response_model=IdentidadResponse, dependencies=[Depends(requiere_robots)])
def canjear_codigo(datos: CanjeRequest, db: Session = Depends(get_db)):
    return SsoService.canjear(db, datos)


@router.get(
    "/usuarios/{usuario_id}",
    response_model=Union[IdentidadResponse, IdentidadInactivaResponse],
    dependencies=[Depends(requiere_robots)],
)
def obtener_identidad(usuario_id: int, db: Session = Depends(get_db)):
    """Quien no existe o está desactivado también es un 200: un 404 lo daría una versión sin esta función."""
    return SsoService.identidad(db, usuario_id)


@router.get("/clubes", response_model=List[ClubPublicoResponse], dependencies=[Depends(requiere_robots)])
def listar_clubes(db: Session = Depends(get_db)):
    return SsoService.clubes(db)
