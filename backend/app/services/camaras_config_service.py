"""Configuración de las cámaras: qué club tiene cada una, su nombre y de dónde salen sus fotos.

Requisitos y diseño: docs/especificaciones/webcams-origen-requisitos.md y webcams-origen-diseno-tecnico.md
"""
import shutil
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models.camara import Camara
from app.models.club import Club
from app.services import camaras_service, recogida_service
from app.utils.errores import ReglaIncumplida

PUERTO_FTP = 21


class NumeroOcupado(ReglaIncumplida):
    """Esa cámara ya es de un club."""


# ==================== CONSULTAS ====================

def del_club(db: Session, club_id: int) -> list[Camara]:
    """También las desactivadas. Son dos como mucho: no hace falta paginar."""
    return db.query(Camara).filter(Camara.club_id == club_id).order_by(Camara.numero).all()


def buscar(db: Session, club_id: int, numero: int, para_cambiar: bool = False) -> Camara | None:
    consulta = db.query(Camara).filter(Camara.club_id == club_id, Camara.numero == numero)
    # Las reglas entre origen y dirección se miran antes de guardar: que nadie cambie la ficha entretanto
    return (consulta.with_for_update() if para_cambiar else consulta).first()


def _disponible() -> bool:
    return bool(settings.camaras_dir) and Path(settings.camaras_dir).is_dir()


def libres(db: Session) -> list[tuple[int, int]]:
    """Números sin club, con las fotos que tienen esperando en la entrada del FTP."""
    if not _disponible():
        return []
    ocupados = {numero for numero, in db.query(Camara.numero)}
    return [(n, sum(1 for _ in Path(settings.camaras_dir, "entrada", str(n)).glob("*.jpg")))
            for n in camaras_service.NUMEROS if n not in ocupados]


def datos_ftp(numero: int) -> dict:
    """Lo que hay que escribir en la cámara. La contraseña solo la conoce el servidor FTP."""
    return {"servidor": settings.ftp_ip_publica.strip() or None, "puerto": PUERTO_FTP,
            "usuario": f"camara{numero}", "carpeta": f"/{numero}"}


# ==================== CAMBIOS ====================

def _cifrada(url: str | None) -> str | None:
    url = (url or "").strip()
    if not url:
        return None
    recogida_service.validar_url(url)
    return recogida_service.cifrar(url)


def asignar(db: Session, club: Club, numero: int, nombre: str, origen: str = "ftp", url: str | None = None,
            conservar_imagenes: bool = False) -> Camara:
    """Da a un club un número libre. Las fotos que esperan en la entrada las trata el archivado, según el origen."""
    if numero not in camaras_service.NUMEROS:
        raise ReglaIncumplida("La cámara tiene que ser la 1 o la 2")
    if not _disponible():
        raise ReglaIncumplida("La carpeta de las cámaras no está disponible en el servidor (CAMARAS_CARPETA)")
    cifrada = _cifrada(url)
    if origen == "http" and not cifrada:
        raise ReglaIncumplida("Escribe la dirección de la foto para usar HTTP")
    ocupada = f"La cámara {numero} ya está dada de alta"
    if db.query(Camara.id).filter(Camara.numero == numero).first():
        raise NumeroOcupado(ocupada)
    if not conservar_imagenes and camaras_service.imagenes_archivadas(numero):
        # Podrían ser de otro club que tuvo esta cámara
        raise ReglaIncumplida(f"La cámara {numero} tiene imágenes archivadas de antes. "
                              "Si son de este club, dala de alta en el servidor con --conservar-imagenes")
    if not conservar_imagenes:  # Antes de guardar: que los socios no lleguen a ver los vídeos de otro club
        shutil.rmtree(camaras_service.carpeta_animaciones(numero), ignore_errors=True)
    camara = Camara(club_id=club.id, numero=numero, nombre=nombre, origen=origen, url_recogida=cifrada)
    db.add(camara)
    try:
        db.commit()
    except IntegrityError as error:  # Otra persona la ha asignado a la vez
        db.rollback()
        raise NumeroOcupado(ocupada) from error
    return camara


def dar_de_alta(db: Session, numero: int, slug: str, nombre: str, conservar_imagenes: bool = False,
                origen: str = "ftp") -> Camara:
    """Como asignar, con el nombre corto del club. La usa la orden del servidor."""
    club = db.query(Club).filter(Club.slug == slug).first()
    if not club:
        raise ReglaIncumplida("No hay ningún club con ese nombre corto")
    return asignar(db, club, numero, nombre, origen, conservar_imagenes=conservar_imagenes)


def editar(db: Session, camara: Camara, nombre: str | None = None, origen: str | None = None,
           url: str | None = None) -> None:
    """Cambia solo lo que se le da, todo o nada. Una dirección vacía la borra."""
    nuevo = origen or camara.origen
    cifrada = camara.url_recogida if url is None else _cifrada(url)
    if nuevo == "http" and not cifrada:
        raise ReglaIncumplida("Elige otro origen antes de quitar la dirección" if camara.origen == "http"
                              else "Escribe la dirección de la foto para usar HTTP")
    if url is not None or (nuevo == "http" and camara.origen != "http"):
        # El último intento era de otra dirección, o de otra época
        camara.recogida_intento_en = camara.recogida_error = None
    camara.origen, camara.url_recogida = nuevo, cifrada
    if nombre is not None:
        camara.nombre = nombre
    db.commit()
