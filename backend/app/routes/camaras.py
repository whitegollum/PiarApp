"""Cámaras del club: ver sus imágenes, que solo se obtienen aquí, y configurar la recogida por URL"""
from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database.db import get_db
from app.dependencies import requiere_admin, requiere_miembro
from app.models.camara import Camara
from app.models.usuario import Usuario
from app.schemas.camara import PruebaRequest, PruebaResponse, RecogidaResponse, RecogidaUpdate
from app.services import animaciones_service, camaras_service, recogida_service
from app.utils.errores import ReglaIncumplida

router = APIRouter()

Numero = Annotated[int, Path(ge=1, le=2)]


def _camara(db: Session, club_id: int, numero: int) -> Camara:
    camara = db.query(Camara).filter(
        Camara.club_id == club_id, Camara.numero == numero, Camara.activa.is_(True)).first()
    if not camara:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cámara no encontrada")
    return camara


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
    numero: Numero,
    vista: Literal["reciente", "dia", "mes", "anio"] = "reciente",
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db),
):
    """La imagen más reciente, o la animación del último día, mes o año. `Last-Modified` es la hora de la última imagen."""
    camara = _camara(db, club_id, numero)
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


# ==================== RECOGIDA POR URL ====================

def _recogida(camara: Camara) -> RecogidaResponse:
    intento = camara.recogida_intento_en
    if intento and intento.tzinfo is None:  # SQLite no guarda la zona
        intento = intento.replace(tzinfo=timezone.utc)
    return RecogidaResponse(
        numero=camara.numero, nombre=camara.nombre, tiene_url=bool(camara.url_recogida),
        servidor=recogida_service.servidor(camara), recogida_activa=camara.recogida_activa,
        recogida_intento_en=intento, recogida_error=camara.recogida_error)


@router.get("/{club_id}/camaras", response_model=list[RecogidaResponse])
def listar_camaras(club_id: int, current_user: Usuario = Depends(requiere_admin), db: Session = Depends(get_db)):
    """Cámaras del club y cómo va su recogida. Son dos como mucho."""
    camaras = db.query(Camara).filter(Camara.club_id == club_id, Camara.activa.is_(True)).order_by(Camara.numero)
    return [_recogida(c) for c in camaras]


@router.put("/{club_id}/camaras/{numero}/recogida", response_model=RecogidaResponse)
def configurar_recogida(
    club_id: int,
    numero: Numero,
    datos: RecogidaUpdate,
    current_user: Usuario = Depends(requiere_admin),
    db: Session = Depends(get_db),
):
    """Pone, cambia o quita la URL, y activa o para la recogida."""
    camara = _camara(db, club_id, numero)
    try:
        recogida_service.configurar(db, camara, datos.url, datos.activa)
    except recogida_service.UrlNoValida as error:
        # No en el esquema: el 422 de FastAPI devuelve lo recibido, y puede llevar una clave
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error)) from error
    return _recogida(camara)


@router.post("/{club_id}/camaras/{numero}/recogida/probar", response_model=PruebaResponse)
def probar_recogida(
    club_id: int,
    numero: Numero,
    datos: PruebaRequest,
    current_user: Usuario = Depends(requiere_admin),
    db: Session = Depends(get_db),
):
    """Dice si se obtiene una imagen, sin enseñarla."""
    guardada = _camara(db, club_id, numero).url_recogida
    db.close()  # La cámara puede tardar 20 segundos: no se retiene la conexión
    url = (datos.url or "").strip()
    if url:
        try:
            recogida_service.validar_url(url)
        except recogida_service.UrlNoValida as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error)) from error
    elif guardada:
        url = recogida_service.descifrar(guardada)
    else:
        raise ReglaIncumplida("Escribe la dirección de la imagen para probarla")
    try:
        return PruebaResponse(valida=True, bytes=len(recogida_service.descargar(url)))
    except recogida_service.ErrorRecogida as error:
        return PruebaResponse(valida=False, motivo=str(error))
