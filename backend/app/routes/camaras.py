"""Cámaras del club: ver sus imágenes, que solo se obtienen aquí, y configurar la recogida por URL"""
from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database.db import get_db
from app.dependencies import requiere_admin, requiere_miembro
from app.models.camara import Camara
from app.models.club import Club
from app.models.usuario import Usuario
from app.schemas.camara import (
    PruebaRequest, PruebaResponse, RecogidaResponse, RecogidaUpdate, WebcamResponse, WebcamsResponse,
)
from app.services import animaciones_service, camaras_service, recogida_service
from app.utils.errores import ReglaIncumplida

router = APIRouter()

Numero = Annotated[int, Path(ge=1, le=2)]


def _camara(db: Session, club_id: int, numero: int) -> Camara:
    camara = db.query(Camara).filter(
        Camara.club_id == club_id, Camara.numero == numero, Camara.origen != "desactivada").first()
    if not camara:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cámara no encontrada")
    return camara


def _activas(db: Session, club_id: int) -> list[Camara]:
    """Son dos como mucho: no hace falta paginar."""
    return db.query(Camara).filter(Camara.club_id == club_id, Camara.origen != "desactivada").order_by(
        Camara.numero).all()


def _zona(nombre: str | None) -> str:
    """Una que exista: con otra, el navegador no puede dar la hora."""
    try:
        return ZoneInfo(nombre or "").key
    except (KeyError, ValueError, OSError):
        return "Europe/Madrid"


@router.get("/{club_id}/camaras/ultimas", response_model=WebcamsResponse)
def ultimas_imagenes(club_id: int, current_user: Usuario = Depends(requiere_miembro), db: Session = Depends(get_db)):
    """Webcams del club y hora de su última imagen. La lista va vacía si no hay o si están desactivadas en el servidor."""
    camaras = []
    for c in _activas(db, club_id) if settings.camaras_dir else []:
        # No basta con el campo de la ficha: la limpieza ha podido borrar esa imagen
        ultima = camaras_service.ultima_imagen(c)
        camaras.append(WebcamResponse(
            numero=c.numero, nombre=c.nombre, ultima_imagen_en=ultima[1].astimezone(timezone.utc) if ultima else None))
    return WebcamsResponse(
        ahora=datetime.now(timezone.utc), zona_horaria=_zona(db.get(Club, club_id).zona_horaria), camaras=camaras)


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
        tipo = "image/jpeg"
    else:
        ruta = animaciones_service.ruta(numero, vista) if settings.camaras_dir else None
        if not ruta or not ruta.is_file():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Todavía no hay imágenes para esta animación")
        instante = datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc)
        tipo = "video/mp4"
    # Sin guardar: el navegador se lo daría también a otra cuenta que entrara después
    return FileResponse(ruta, media_type=tipo, headers={
        "Cache-Control": "private, no-store", "Last-Modified": format_datetime(instante, usegmt=True)})


# ==================== RECOGIDA POR URL ====================

def _recogida(camara: Camara) -> RecogidaResponse:
    intento = camara.recogida_intento_en
    if intento and intento.tzinfo is None:  # SQLite no guarda la zona
        intento = intento.replace(tzinfo=timezone.utc)
    return RecogidaResponse(
        numero=camara.numero, nombre=camara.nombre, tiene_url=bool(camara.url_recogida),
        servidor=recogida_service.servidor(camara), recogida_activa=camara.origen == "http",
        recogida_intento_en=intento, recogida_error=camara.recogida_error)


@router.get("/{club_id}/camaras", response_model=list[RecogidaResponse])
def listar_camaras(club_id: int, current_user: Usuario = Depends(requiere_admin), db: Session = Depends(get_db)):
    """Cámaras del club y cómo va su recogida."""
    return [_recogida(c) for c in _activas(db, club_id)]


@router.put("/{club_id}/camaras/{numero}/recogida", response_model=RecogidaResponse)
def configurar_recogida(
    club_id: int,
    numero: Numero,
    datos: RecogidaUpdate,
    current_user: Usuario = Depends(requiere_admin),
    db: Session = Depends(get_db),
):
    """Pone, cambia o quita la URL, y activa o para la recogida: activa, el origen es HTTP; parada, FTP."""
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
