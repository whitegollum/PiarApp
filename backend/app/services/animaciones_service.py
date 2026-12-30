"""Vídeos con las imágenes archivadas de cada cámara. Se preparan de antemano: pedirlos no los crea.

    CAMARAS_DIR/animaciones/<n>/{dia,mes,anio}.mp4
"""
import logging
import os
import shutil
import subprocess
import tempfile
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import Lock, Timer
from zoneinfo import ZoneInfo

from PIL import Image
from sqlalchemy.orm import Session

from app.models.camara import Camara
from app.models.club import Club
from app.services import camaras_service

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Vista:
    dias: int
    por_segundo: int


VISTAS = {"dia": Vista(1, 24), "mes": Vista(30, 12), "anio": Vista(365, 24)}
ANCHO = 1280
TIEMPO_LIMITE = 20 * 60  # segundos por vídeo

# Son lentas: de una en una, y sin usar el turno del archivado, que no puede esperar
_una_a_la_vez = Lock()


class ErrorAnimacion(Exception):
    """El vídeo no se ha podido crear. Sigue valiendo el anterior."""


def ruta(numero: int, vista: str) -> Path:
    return camaras_service.carpeta_animaciones(numero) / f"{vista}.mp4"


def elegir(vista: str, imagenes: Iterable[datetime], ahora: datetime, zona: ZoneInfo) -> list[datetime]:
    """Las del día, todas. En las demás, cinco por día, también en los días que conservan más."""
    if vista == "dia":
        return sorted(i for i in imagenes if ahora - i <= timedelta(days=1))
    hoy = ahora.astimezone(zona).date()
    por_dia: dict[date, list[datetime]] = defaultdict(list)
    for i in imagenes:
        dia = i.astimezone(zona).date()
        if (hoy - dia).days <= VISTAS[vista].dias:
            por_dia[dia].append(i)
    return sorted(i for dia, suyas in por_dia.items() for i in camaras_service.las_del_dia(suyas, dia, zona))


def crear_video(imagenes: list[Path], destino: Path, por_segundo: int) -> None:
    """Sustituye el vídeo anterior solo si este sale bien."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ErrorAnimacion("ffmpeg no está instalado")
    with Image.open(imagenes[-1]) as ultima:
        alto = max(2, round(ANCHO * ultima.height / ultima.width / 2) * 2)
    # Todas al tamaño de la última, con bandas si hace falta: la cámara ha podido cambiar de resolución
    filtro = (f"scale={ANCHO}:{alto}:force_original_aspect_ratio=decrease:out_range=tv,"
              f"pad={ANCHO}:{alto}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p")
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".tmp")
    orden = [
        *(("nice", "-n", "15") if os.name == "posix" else ()),
        ffmpeg, "-v", "error", "-y",
        "-threads", "1", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(por_segundo), "-i", "-",
        "-vf", filtro, "-an", "-c:v", "libx264", "-threads", "1", "-preset", "veryfast", "-crf", "28",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4", str(temporal),
    ]
    try:
        # Los errores, a un archivo: una tubería sin leer podría llenarse y bloquear a ffmpeg
        with tempfile.TemporaryFile() as errores:
            with subprocess.Popen(orden, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errores) as proceso:
                limite = Timer(TIEMPO_LIMITE, proceso.kill)
                limite.start()
                try:
                    _enviar(imagenes, proceso)
                    codigo = proceso.wait()
                except BaseException:
                    proceso.kill()
                    raise
                finally:
                    limite.cancel()
            if codigo != 0 or not temporal.is_file() or not temporal.stat().st_size:
                errores.seek(0)
                detalle = errores.read(500).decode(errors="replace").strip()
                raise ErrorAnimacion(f"ffmpeg ha terminado con el código {codigo}. {detalle}")
        os.replace(temporal, destino)
    finally:
        temporal.unlink(missing_ok=True)


def _enviar(imagenes: list[Path], proceso: subprocess.Popen) -> None:
    for imagen in imagenes:
        try:
            datos = imagen.read_bytes()
        except FileNotFoundError:  # La acaba de borrar la limpieza
            continue
        try:
            proceso.stdin.write(datos)
        except OSError:  # ffmpeg ha terminado antes de tiempo: lo explica su código de salida
            break
    try:
        proceso.stdin.close()
    except OSError:
        pass


def _preparar(numero: int, vista: str, archivo: dict[datetime, Path], ahora: datetime, zona: ZoneInfo) -> bool:
    destino = ruta(numero, vista)
    elegidas = elegir(vista, archivo, ahora, zona)
    if not elegidas:
        # Sin nada en el periodo, el vídeo que hubiera ya no es de «las últimas 24 horas»
        destino.unlink(missing_ok=True)
        return False
    ultima = elegidas[-1].timestamp()
    if vista == "dia" and destino.is_file() and destino.stat().st_mtime >= ultima:
        return False
    crear_video([archivo[i] for i in elegidas], destino, VISTAS[vista].por_segundo)
    # La fecha del vídeo es la de su última imagen: así se sabe si hay otras más nuevas
    os.utime(destino, (ultima, ultima))
    logger.info("Cámara %s: animación «%s» con %d imágenes, %.1f MB",
                numero, vista, len(elegidas), destino.stat().st_size / 1e6)
    return True


def actualizar(db: Session, vistas: Iterable[str], ahora: datetime | None = None) -> int:
    """Rehace esas animaciones de las cámaras activas. Devuelve cuántas ha creado."""
    ahora = ahora or datetime.now(timezone.utc)
    camaras = (db.query(Camara.numero, Club.zona_horaria).join(Club, Club.id == Camara.club_id)
               .filter(Camara.origen != "desactivada").order_by(Camara.numero).all())
    db.rollback()  # Se tarda minutos: que no quede una transacción abierta
    creadas = 0
    with _una_a_la_vez:
        for numero, nombre_zona in camaras:
            archivo = camaras_service.imagenes_archivadas(numero)
            for vista in vistas:
                try:
                    creadas += _preparar(numero, vista, archivo, ahora, ZoneInfo(nombre_zona or "Europe/Madrid"))
                except (ErrorAnimacion, OSError, ValueError, KeyError):  # KeyError: zona horaria mal escrita
                    logger.exception("Cámara %s: no se ha podido crear la animación «%s»", numero, vista)
    return creadas


def actualizar_dia(db: Session) -> int:
    return actualizar(db, ["dia"])


def actualizar_mes_y_anio(db: Session) -> int:
    return actualizar(db, ["mes", "anio"])
