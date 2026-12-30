"""Archivo de las imágenes de las cámaras: comprobarlas, ordenarlas, aligerarlas y vigilar el espacio.
Los vídeos los crea animaciones_service.

Requisitos y diseño: docs/especificaciones/webcams-requisitos.md y webcams-diseno-tecnico.md

    CAMARAS_DIR/entrada/<n>/<hora UTC>-<aleatorio>.jpg    lo que deja el servidor FTP
    CAMARAS_DIR/recogida/<n>/...                          lo que trae recogida_service, con los mismos nombres
                                                          De las dos, solo se archiva la del origen de la cámara
    CAMARAS_DIR/archivo/<n>/AAAA/MM/DD/HHMM.jpg           lo comprobado, una por minuto, en UTC
"""
import asyncio
import io
import logging
import os
import re
import shutil
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo

from PIL import Image
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import settings
from app.models.camara import Camara
from app.models.club import Club
from app.models.usuario import Usuario
from app.services.email_service import EmailService, ErrorEmail
from app.utils.errores import ReglaIncumplida

logger = logging.getLogger(__name__)

NUMEROS = (1, 2)
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELES = 40_000_000

# Conservación, en días naturales del club
DIAS_COMPLETOS = 1    # hoy y ayer
DIAS_POR_HORA = 8
DIAS_TOTAL = 365
HORAS_DEL_DIA = (9, 11, 13, 15, 17)
MARGEN = timedelta(hours=1)
INTOCABLE = timedelta(hours=24)

AVISO_ESPACIO = 0.8

_NOMBRE_ENTRADA = re.compile(r"(\d{8}T\d{12})Z-[0-9a-f]{8}\.jpg")
_NOMBRE_ARCHIVO = re.compile(r"(\d{4})/(\d{2})/(\d{2})/(\d{4})\.jpg")

# Las tareas programadas van en hilos distintos, y todas mueven o borran archivos
_uno_a_la_vez = Lock()

# Carpetas de las que ya se ha avisado que se descarta lo que llega, para no repetirlo cada minuto
_descartando: set[Path] = set()


class ImagenNoValida(Exception):
    """El motivo se registra."""


def _raiz() -> Path:
    raiz = Path(settings.camaras_dir)
    if not settings.camaras_dir or not raiz.is_dir():
        raise RuntimeError("La carpeta de las cámaras (CAMARAS_DIR) no está disponible")
    return raiz


# ==================== ARCHIVADO ====================

def comprobar_imagen(datos: bytes) -> None:
    """Abre la imagen entera: una subida cortada a medias puede llegar como si estuviera completa."""
    if len(datos) > MAX_BYTES:
        raise ImagenNoValida("demasiado grande")
    try:
        with Image.open(io.BytesIO(datos), formats=["JPEG"]) as imagen:
            if imagen.width * imagen.height > MAX_PIXELES:
                raise ImagenNoValida("demasiados píxeles")
            imagen.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ImagenNoValida("no es un JPEG completo") from error


def ruta_archivo(numero: int, instante: datetime) -> Path:
    return _raiz() / "archivo" / str(numero) / f"{instante.astimezone(timezone.utc):%Y/%m/%d/%H%M}.jpg"


def carpeta_recogida(numero: int) -> Path:
    return _raiz() / "recogida" / str(numero)


def carpeta_animaciones(numero: int) -> Path:
    return _raiz() / "animaciones" / str(numero)


def _hora_de_llegada(archivo: Path) -> datetime:
    nombre = _NOMBRE_ENTRADA.fullmatch(archivo.name)
    if not nombre:
        raise ImagenNoValida("tiene un nombre que no es nuestro")
    try:
        return datetime.strptime(nombre[1], "%Y%m%dT%H%M%S%f").replace(tzinfo=timezone.utc)
    except ValueError as error:
        raise ImagenNoValida("fecha imposible") from error


def _archivar_una(numero: int, archivo: Path) -> datetime | None:
    """Devuelve la hora de la imagen si se archiva. None si ese minuto ya tenía una."""
    llegada = _hora_de_llegada(archivo)
    destino = ruta_archivo(numero, llegada)
    if destino.exists():
        archivo.unlink()
        return None
    if archivo.stat().st_size > MAX_BYTES:
        raise ImagenNoValida("demasiado grande")
    comprobar_imagen(archivo.read_bytes())
    destino.parent.mkdir(parents=True, exist_ok=True)
    os.replace(archivo, destino)
    return llegada


def _descartar(numero: int, origen: str, carpeta: Path) -> None:
    """Borra lo que llega por una vía que no es la elegida: si se quedara, llenaría la entrada."""
    borradas = 0
    try:
        for archivo in carpeta.glob("*.jpg"):
            archivo.unlink()
            borradas += 1
    except OSError:
        logger.exception("Cámara %s: no se puede borrar lo que se descarta", numero)
    if borradas and carpeta not in _descartando:
        _descartando.add(carpeta)
        logger.warning("Cámara %s: su origen es «%s» y llegan fotos a %s. Se descartan (%d por ahora)",
                       numero, origen, carpeta.parent.name, borradas)


def archivar(db: Session) -> int:
    """Archiva lo que llega por el origen de cada cámara y descarta lo demás. Devuelve cuántas.

    Lo que envíe una cámara sin ficha se queda esperando, para archivarlo cuando se dé de alta.
    """
    with _uno_a_la_vez:
        raiz, total = _raiz(), 0
        camaras = db.query(Camara.numero, Camara.origen).order_by(Camara.numero).all()
        db.rollback()  # Con mucho pendiente se tarda: que no quede una transacción abierta
        for numero, origen in camaras:
            vias = {"ftp": raiz / "entrada" / str(numero), "http": carpeta_recogida(numero)}
            elegida, ultima = vias.pop(origen, None), None
            for carpeta in vias.values():
                _descartar(numero, origen, carpeta)
            if not elegida:
                continue
            _descartando.discard(elegida)
            try:
                for archivo in sorted(elegida.glob("*.jpg")):  # el nombre empieza por la hora
                    try:
                        llegada = _archivar_una(numero, archivo)
                    except ImagenNoValida as motivo:
                        logger.warning("Cámara %s: imagen descartada, %s", numero, motivo)
                        archivo.unlink()
                        continue
                    if llegada:
                        total, ultima = total + 1, llegada
            except OSError:
                # Un problema del disco: lo pendiente se queda en la entrada para la próxima vez
                logger.exception("Cámara %s: no se puede archivar", numero)
            if ultima:
                db.query(Camara).filter(
                    Camara.numero == numero,
                    or_(Camara.ultima_imagen_en.is_(None), Camara.ultima_imagen_en < ultima),
                ).update({Camara.ultima_imagen_en: ultima}, synchronize_session=False)
                db.commit()
        return total


def ultima_imagen(camara: Camara) -> tuple[Path, datetime] | None:
    """La más reciente y su hora, sin recorrer el archivo entero."""
    if camara.ultima_imagen_en:
        instante = camara.ultima_imagen_en
        if instante.tzinfo is None:  # SQLite no guarda la zona
            instante = instante.replace(tzinfo=timezone.utc)
        ruta = ruta_archivo(camara.numero, instante)
        if ruta.is_file():
            return ruta, instante
    # Si la cámara lleva días parada, la limpieza ha podido borrar justo esa: vale la última que quede
    ruta = _ultima_en(_raiz() / "archivo" / str(camara.numero), (r"\d{4}", r"\d{2}", r"\d{2}", r"\d{4}\.jpg"))
    if not ruta:
        return None
    return ruta, datetime.strptime("/".join(ruta.parts[-4:]), "%Y/%m/%d/%H%M.jpg").replace(tzinfo=timezone.utc)


def _ultima_en(carpeta: Path, niveles: tuple[str, ...]) -> Path | None:
    if not carpeta.is_dir():
        return None
    for nombre in sorted((n for n in os.listdir(carpeta) if re.fullmatch(niveles[0], n)), reverse=True):
        ruta = carpeta / nombre
        encontrada = ruta if len(niveles) == 1 else _ultima_en(ruta, niveles[1:])
        if encontrada:
            return encontrada
    return None


# ==================== LIMPIEZA ====================

def las_del_dia(imagenes: Iterable[datetime], dia: date, zona: ZoneInfo) -> set[datetime]:
    """Las más próximas a las 9, 11, 13, 15 y 17 h, elegidas entre la primera de cada hora."""
    por_hora = _primera_de_cada_hora(imagenes)
    elegidas = set()
    for hora in HORAS_DEL_DIA:
        objetivo = datetime.combine(dia, time(hora), zona).astimezone(timezone.utc)
        cercanas = [i for i in por_hora if abs(i - objetivo) <= MARGEN]
        if cercanas:
            # Con la misma distancia, la posterior
            elegidas.add(min(cercanas, key=lambda i: (abs(i - objetivo), i < objetivo)))
    return elegidas


def _primera_de_cada_hora(imagenes: Iterable[datetime]) -> list[datetime]:
    primeras: dict[datetime, datetime] = {}
    for i in sorted(imagenes):
        primeras.setdefault(i.replace(minute=0, second=0, microsecond=0), i)
    return list(primeras.values())


def conservar(imagenes: Iterable[datetime], hoy: date, zona: ZoneInfo) -> set[datetime]:
    """Cuáles se quedan, según la antigüedad de su día en la hora del club.

    Solo depende de lo que recibe: repetirlo, o saltarse días, lleva al mismo resultado.
    """
    por_dia: dict[date, list[datetime]] = defaultdict(list)
    for i in imagenes:
        por_dia[i.astimezone(zona).date()].append(i)
    quedan: set[datetime] = set()
    for dia, las_suyas in por_dia.items():
        antiguedad = (hoy - dia).days
        if antiguedad <= DIAS_COMPLETOS:
            quedan.update(las_suyas)
        elif antiguedad <= DIAS_POR_HORA:
            quedan.update(_primera_de_cada_hora(las_suyas))
        elif antiguedad <= DIAS_TOTAL:
            quedan.update(las_del_dia(las_suyas, dia, zona))
    return quedan


def imagenes_archivadas(numero: int) -> dict[datetime, Path]:
    """Solo archivos con el nombre esperado: es lo único que la limpieza puede borrar."""
    raiz, encontradas = _raiz() / "archivo" / str(numero), {}
    for carpeta, _, nombres in os.walk(raiz):
        for nombre in nombres:
            ruta = Path(carpeta, nombre)
            partes = _NOMBRE_ARCHIVO.fullmatch(ruta.relative_to(raiz).as_posix())
            if not partes:
                continue
            try:
                instante = datetime.strptime("".join(partes.groups()), "%Y%m%d%H%M")
            except ValueError:
                continue
            encontradas[instante.replace(tzinfo=timezone.utc)] = ruta
    return encontradas


@dataclass
class Limpieza:
    numero: int
    total: int
    simulada: bool
    # Día del club -> (había, quedan), solo de los días en los que se borra algo
    dias: dict[date, tuple[int, int]] = field(default_factory=dict)
    bytes: int = 0

    @property
    def borradas(self) -> int:
        return sum(habia - quedan for habia, quedan in self.dias.values())


def _borrar(ruta: Path) -> int:
    """Devuelve lo que ocupaba. Quita también las carpetas que se queden vacías."""
    ocupaba = ruta.stat().st_size
    ruta.unlink()
    for carpeta in list(ruta.parents)[:3]:  # día, mes y año
        try:
            carpeta.rmdir()
        except OSError:  # Aún tiene imágenes
            break
    return ocupaba


def limpiar(db: Session, ahora: datetime | None = None, simular: bool | None = None) -> list[Limpieza]:
    """Aligera el archivo de cada cámara. Simulando, solo cuenta lo que borraría."""
    ahora = ahora or datetime.now(timezone.utc)
    simular = settings.camaras_limpieza_simulada if simular is None else simular
    camaras = db.query(Camara.numero, Club.zona_horaria).join(Club, Club.id == Camara.club_id).order_by(Camara.numero).all()
    db.rollback()
    resultado = []
    with _uno_a_la_vez:
        for numero, nombre_zona in camaras:
            try:
                resultado.append(_limpiar_camara(numero, ZoneInfo(nombre_zona or "Europe/Madrid"), ahora, simular))
            except (OSError, ValueError, KeyError):  # Disco, o una zona horaria mal escrita
                logger.exception("Cámara %s: no se ha podido limpiar", numero)
    return resultado


def _limpiar_camara(numero: int, zona: ZoneInfo, ahora: datetime, simular: bool) -> Limpieza:
    imagenes = imagenes_archivadas(numero)
    quedan = conservar(imagenes, ahora.astimezone(zona).date(), zona)
    sobran = [i for i in sorted(imagenes) if i not in quedan and ahora - i > INTOCABLE]
    limpieza = Limpieza(numero, len(imagenes), simular)
    por_dia: dict[date, int] = defaultdict(int)
    for i in imagenes:
        por_dia[i.astimezone(zona).date()] += 1
    for i in sobran:
        limpieza.bytes += imagenes[i].stat().st_size if simular else _borrar(imagenes[i])
        dia = i.astimezone(zona).date()
        habia, siguen = limpieza.dias.get(dia, (por_dia[dia], por_dia[dia]))
        limpieza.dias[dia] = (habia, siguen - 1)
    logger.info(
        "Limpieza%s de la cámara %s: %s %d de %d imágenes, %.2f GB", " SIMULADA" if simular else "", numero,
        "borraría" if simular else "borradas", limpieza.borradas, limpieza.total, limpieza.bytes / 1e9)
    return limpieza


# ==================== ESPACIO ====================

def espacio_usado() -> int:
    total = 0
    for carpeta, _, nombres in os.walk(_raiz()):
        for nombre in nombres:
            try:
                total += os.stat(os.path.join(carpeta, nombre)).st_size
            except FileNotFoundError:  # El servidor FTP acaba de cambiarle el nombre
                continue
    return total


def controlar_espacio(db: Session, ahora: datetime | None = None) -> int:
    """Borra lo más antiguo si se pasa del máximo, y avisa antes de llegar. Devuelve lo que queda ocupado.

    Protege el disco, que comparte con la base de datos: borra también con la limpieza en simulación.
    """
    ahora = ahora or datetime.now(timezone.utc)
    maximo = int(settings.camaras_max_gb * 1e9)
    with _uno_a_la_vez:
        usado = espacio_usado()
        mayor = usado
        if usado > maximo:
            # También las de cámaras sin ficha, que la limpieza no mira
            todas = sorted((i, str(ruta), ruta) for n in NUMEROS for i, ruta in imagenes_archivadas(n).items())
            borradas = 0
            for instante, _, ruta in todas:
                if usado <= maximo or ahora - instante <= INTOCABLE:
                    break
                usado -= _borrar(ruta)
                borradas += 1
            logger.warning("Las cámaras superaban su espacio: borradas las %d imágenes más antiguas", borradas)
            if usado > maximo:
                logger.error("Las cámaras siguen por encima de su espacio, y solo quedan imágenes de hoy o sin archivar")
    _avisar_del_espacio(db, mayor, maximo)
    return usado


def _avisar_del_espacio(db: Session, usado: int, maximo: int) -> None:
    # Un archivo, para no repetir el correo cada hora ni al reiniciar
    avisado = _raiz() / ".aviso-espacio"
    if usado < maximo * AVISO_ESPACIO:
        avisado.unlink(missing_ok=True)
        return
    if avisado.exists():
        return
    logger.warning("Las cámaras ocupan %.1f de %.1f GB", usado / 1e9, maximo / 1e9)
    correos = [c for (c,) in db.query(Usuario.email).filter(Usuario.es_superadmin.is_(True), Usuario.activo.is_(True))]
    db.rollback()
    enviados = 0
    for correo in correos:
        try:
            asyncio.run(EmailService.enviar_aviso_espacio_camaras(correo, usado / 1e9, maximo / 1e9))
            enviados += 1
        except ErrorEmail as error:
            logger.error("Aviso de espacio sin enviar: %s", error)
    if enviados:
        avisado.touch()


# ==================== ALTA ====================

def dar_de_alta(db: Session, numero: int, slug: str, nombre: str, conservar_imagenes: bool = False,
                origen: str = "ftp") -> Camara:
    if numero not in NUMEROS:
        raise ReglaIncumplida("La cámara tiene que ser la 1 o la 2")
    club = db.query(Club).filter(Club.slug == slug).first()
    if not club:
        raise ReglaIncumplida("No hay ningún club con ese nombre corto")
    if db.query(Camara.id).filter(Camara.numero == numero).first():
        raise ReglaIncumplida(f"La cámara {numero} ya está dada de alta")
    if not conservar_imagenes and imagenes_archivadas(numero):
        # Podrían ser de otro club que tuvo esta cámara
        raise ReglaIncumplida(f"La cámara {numero} tiene imágenes archivadas de antes")
    if not conservar_imagenes:
        shutil.rmtree(carpeta_animaciones(numero), ignore_errors=True)
    camara = Camara(club_id=club.id, numero=numero, nombre=nombre, origen=origen)
    db.add(camara)
    db.commit()
    return camara
