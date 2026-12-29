"""Endpoints de Canales - Coordinación de frecuencias entre pilotos"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, status
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.models.usuario import Usuario
from app.dependencies import requiere_miembro
from app.schemas.canal import CanalesPanel, CanalOcupacionResponse, OcuparCanalRequest
from app.services.canal_service import CanalService, TOTAL_CANALES

router = APIRouter()


@router.get("/{club_id}/canales", response_model=CanalesPanel)
async def obtener_panel_canales(
    club_id: int,
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db)
):
    """Obtener el estado completo del panel de canales"""
    return CanalService.obtener_panel(db, club_id)


@router.post("/{club_id}/canales/{canal_numero}/ocupar")
async def ocupar_canal(
    club_id: int,
    canal_numero: int,
    body: Optional[OcuparCanalRequest] = None,
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db)
):
    """Ocupar un canal (opcionalmente una subfrecuencia, p.ej. 'O4-5'/'O4-6')"""
    if canal_numero < 1 or canal_numero > TOTAL_CANALES:
        raise HTTPException(status_code=400, detail=f"Canal debe estar entre 1 y {TOTAL_CANALES}")

    try:
        CanalService.ocupar_canal(db, club_id, canal_numero, current_user.id, sub_canal=body.sub_canal if body else None)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return CanalService.obtener_panel(db, club_id)


@router.post("/{club_id}/canales/{canal_numero}/liberar")
async def liberar_canal(
    club_id: int,
    canal_numero: int,
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db)
):
    """Liberar un canal (dejar de ocuparlo)"""
    if canal_numero < 1 or canal_numero > TOTAL_CANALES:
        raise HTTPException(status_code=400, detail=f"Canal debe estar entre 1 y {TOTAL_CANALES}")

    CanalService.liberar_canal(db, club_id, canal_numero, current_user.id)
    return CanalService.obtener_panel(db, club_id)


@router.post("/{club_id}/canales/{canal_numero}/vuelo")
async def toggle_vuelo(
    club_id: int,
    canal_numero: int,
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db)
):
    """Toggle del estado de vuelo en un canal"""
    if canal_numero < 1 or canal_numero > TOTAL_CANALES:
        raise HTTPException(status_code=400, detail=f"Canal debe estar entre 1 y {TOTAL_CANALES}")

    result = CanalService.toggle_vuelo(db, club_id, canal_numero, current_user.id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No puedes volar: hay otro piloto volando en este canal o no estás en el canal"
        )

    return CanalService.obtener_panel(db, club_id)
