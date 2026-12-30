"""Imágenes de las cámaras del club. Es la única forma de obtenerlas"""
from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database.db import get_db
from app.dependencies import requiere_miembro
from app.models.camara import Camara
from app.models.usuario import Usuario
from app.services import animaciones_service, camaras_service

router = APIRouter()


@router.get(
    "/{club_id}/camaras/{numero}/imagen",
    response_class=FileResponse,
    responses={
        200: {"description": "La imagen más reciente o la animación pedida", "content": {
            "image/jpeg": {"schema": {"type": "string", "format": "binary"}},
            "video/mp4": {"schema": {"type": "string", "format": "binary"}},
        }},
        404: {"description": "La cámara no existe en este club, o aún no hay imágenes"},
    },
)
def obtener_imagen(
    club_id: int,
    numero: Annotated[int, Path(ge=1, le=2)],
    vista: Literal["reciente", "dia", "mes", "anio"] = "reciente",
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db),
):
    """La imagen más reciente, o la animación del último día, mes o año. `Last-Modified` es la hora de la última imagen."""
    camara = db.query(Camara).filter(
        Camara.club_id == club_id, Camara.numero == numero, Camara.activa.is_(True)).first()
    if not camara:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cámara no encontrada")
    # La descarga puede ser larga y FastAPI no cierra la sesión hasta que termina
    db.expunge(camara)
    db.close()

    if vista == "reciente":
        ultima = camaras_service.ultima_imagen(camara) if settings.camaras_dir else None
        if not ultima:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Esta cámara todavía no ha enviado ninguna imagen")
        ruta, instante = ultima
        tipo, cache = "image/jpeg", "private, no-store"
    else:
        ruta = animaciones_service.ruta(numero, vista) if settings.camaras_dir else None
        if not ruta or not ruta.is_file():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Todavía no hay imágenes para esta animación")
        instante = datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc)
        tipo, cache = "video/mp4", "private, max-age=600"
    return FileResponse(ruta, media_type=tipo, headers={
        "Cache-Control": cache, "Last-Modified": format_datetime(instante, usegmt=True)})
