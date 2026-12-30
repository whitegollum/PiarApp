"""Cámaras del club: ver sus imágenes, que solo se obtienen aquí, y elegir de dónde salen"""
from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database.db import get_db
from app.dependencies import requiere_admin, requiere_miembro, requiere_superadmin
from app.models.camara import Camara
from app.models.club import Club
from app.models.usuario import Usuario
from app.schemas.camara import (
    CamaraCreate, CamaraResponse, CamarasResponse, CamaraUpdate, LibreResponse, PruebaRequest, PruebaResponse,
    WebcamResponse, WebcamsResponse,
)
from app.services import animaciones_service, camaras_config_service, camaras_service, recogida_service
from app.utils.errores import ReglaIncumplida

router = APIRouter()

Numero = Annotated[int, Path(ge=1, le=2)]


def _visible(db: Session, club_id: int, numero: int) -> Camara:
    """La que ven los socios: una desactivada, para ellos, no existe."""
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
    camara = _visible(db, club_id, numero)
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


# ==================== CONFIGURACIÓN ====================

def _utc(instante: datetime | None) -> datetime | None:
    """SQLite no guarda la zona."""
    return instante.replace(tzinfo=timezone.utc) if instante and instante.tzinfo is None else instante


def _respuesta(c: Camara) -> CamaraResponse:
    return CamaraResponse(
        numero=c.numero, nombre=c.nombre, origen=c.origen, ultima_imagen_en=_utc(c.ultima_imagen_en),
        tiene_url=bool(c.url_recogida), servidor=recogida_service.servidor(c),
        recogida_intento_en=_utc(c.recogida_intento_en), recogida_error=c.recogida_error,
        ftp=camaras_config_service.datos_ftp(c.numero))


def _del_club(db: Session, club_id: int, numero: int, para_cambiar: bool = False) -> Camara:
    camara = camaras_config_service.buscar(db, club_id, numero, para_cambiar)
    if not camara:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cámara no encontrada")
    return camara


def _url_no_valida(error: recogida_service.UrlNoValida) -> HTTPException:
    """No se comprueba en el esquema para no devolver lo recibido: puede llevar una clave."""
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error))


@router.get("/{club_id}/camaras", response_model=CamarasResponse)
def listar_camaras(club_id: int, current_user: Usuario = Depends(requiere_admin), db: Session = Depends(get_db)):
    """Cámaras del club, también las desactivadas. A un superadministrador, además, los números libres."""
    libres = camaras_config_service.libres(db) if current_user.es_superadmin else []
    return CamarasResponse(
        ahora=datetime.now(timezone.utc), zona_horaria=_zona(db.get(Club, club_id).zona_horaria),
        camaras=[_respuesta(c) for c in camaras_config_service.del_club(db, club_id)],
        libres=[LibreResponse(numero=n, fotos_esperando=fotos, ftp=camaras_config_service.datos_ftp(n))
                for n, fotos in libres])


@router.post("/{club_id}/camaras", response_model=CamaraResponse, status_code=status.HTTP_201_CREATED)
def asignar_camara(
    club_id: int,
    datos: CamaraCreate,
    current_user: Usuario = Depends(requiere_superadmin),
    db: Session = Depends(get_db),
):
    """Da al club un número libre. Solo un superadministrador: sus fotos en espera podrían ser de otro club."""
    club = db.get(Club, club_id)
    if not club:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Club no encontrado")
    try:
        return _respuesta(camaras_config_service.asignar(db, club, datos.numero, datos.nombre, datos.origen, datos.url))
    except camaras_config_service.NumeroOcupado as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    except recogida_service.UrlNoValida as error:
        raise _url_no_valida(error) from error


@router.put("/{club_id}/camaras/{numero}", response_model=CamaraResponse)
def editar_camara(
    club_id: int,
    numero: Numero,
    datos: CamaraUpdate,
    current_user: Usuario = Depends(requiere_admin),
    db: Session = Depends(get_db),
):
    """Cambia el nombre, el origen o la dirección. No toca las fotos guardadas."""
    camara = _del_club(db, club_id, numero, para_cambiar=True)
    try:
        camaras_config_service.editar(db, camara, datos.nombre, datos.origen, datos.url)
    except recogida_service.UrlNoValida as error:
        raise _url_no_valida(error) from error
    return _respuesta(camara)


@router.post("/{club_id}/camaras/{numero}/recogida/probar", response_model=PruebaResponse)
def probar_recogida(
    club_id: int,
    numero: Numero,
    datos: PruebaRequest,
    current_user: Usuario = Depends(requiere_admin),
    db: Session = Depends(get_db),
):
    """Dice si se obtiene una imagen, sin enseñarla."""
    guardada = _del_club(db, club_id, numero).url_recogida
    db.close()  # La cámara puede tardar 20 segundos: no se retiene la conexión
    url = (datos.url or "").strip()
    if url:
        try:
            recogida_service.validar_url(url)
        except recogida_service.UrlNoValida as error:
            raise _url_no_valida(error) from error
    elif guardada:
        url = recogida_service.descifrar(guardada)
    else:
        raise ReglaIncumplida("Escribe la dirección de la imagen para probarla")
    try:
        return PruebaResponse(valida=True, bytes=len(recogida_service.descargar(url)))
    except recogida_service.ErrorRecogida as error:
        return PruebaResponse(valida=False, motivo=str(error))
