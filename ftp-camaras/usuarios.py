"""Quién puede subir y a qué carpeta. Los usuarios están en un JSON que escribe nueva_camara.py."""
import hashlib
import hmac
import json
import logging
import time
from pathlib import Path

from pyftpdlib.exceptions import AuthenticationFailed

logger = logging.getLogger("ftp_camaras")

CARPETAS = ("1", "2")
MAX_FALLOS = 5
BLOQUEO_SEGUNDOS = 15 * 60


def resumir(clave: str, sal: bytes) -> str:
    return hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1).hex()


def leer(ruta: Path) -> dict[str, dict[str, str]]:
    """{usuario: {carpeta, sal, clave}}. Falla si algo no cuadra, para no aceptar un archivo a medias."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    for usuario, u in datos.items():
        bytes.fromhex(u["sal"]), bytes.fromhex(u["clave"])
        if u["carpeta"] not in CARPETAS:
            raise ValueError(f"Carpeta no válida para {usuario}")
    return datos


class Autorizador:
    """Interfaz que espera pyftpdlib. Solo concede escritura."""

    def __init__(self, ruta: Path, dir_entrada: Path):
        self._ruta = ruta
        self._dir_entrada = dir_entrada
        self._version: tuple[int, int] | None = None
        self._usuarios: dict[str, dict[str, str]] = {}
        # Por dirección y usuario: las dos cámaras salen por la misma dirección, y una no debe bloquear a la otra
        self._fallos: dict[tuple[str, str], tuple[int, float]] = {}
        self._recargar()

    def _recargar(self) -> None:
        """Relee el archivo si ha cambiado. Si está mal, siguen valiendo los usuarios anteriores."""
        try:
            info = self._ruta.stat()
            version = (info.st_mtime_ns, info.st_size)
            if version == self._version:
                return
            self._version = version
            self._usuarios = leer(self._ruta)
            logger.info("Cámaras configuradas: %s", ", ".join(sorted(self._usuarios)) or "ninguna")
        except FileNotFoundError:
            if self._version is not None or not self._usuarios:
                logger.warning("No existe el archivo de usuarios: no se acepta a nadie")
            self._version, self._usuarios = None, {}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            logger.error("Archivo de usuarios no válido, se ignora: %s", type(error).__name__)

    def carpeta(self, usuario: str) -> str:
        return self._usuarios[usuario]["carpeta"]

    def validate_authentication(self, usuario: str, clave: str, handler) -> None:
        self._recargar()
        datos = self._usuarios.get(usuario)
        if datos is None:
            logger.warning("Acceso rechazado desde %s: usuario desconocido", handler.remote_ip)
            raise AuthenticationFailed

        ahora, quien = time.monotonic(), (handler.remote_ip, usuario)
        self._fallos = {k: v for k, v in self._fallos.items() if ahora - v[1] < BLOQUEO_SEGUNDOS}
        fallos = self._fallos.get(quien, (0, 0.0))[0]
        if fallos >= MAX_FALLOS:
            raise AuthenticationFailed
        if not hmac.compare_digest(resumir(clave, bytes.fromhex(datos["sal"])), datos["clave"]):
            self._fallos[quien] = (fallos + 1, ahora)
            logger.warning("Contraseña errónea de %s desde %s (%d de %d)",
                           usuario, handler.remote_ip, fallos + 1, MAX_FALLOS)
            raise AuthenticationFailed
        self._fallos.pop(quien, None)

    def get_home_dir(self, usuario: str) -> str:
        return str(self._dir_entrada / self.carpeta(usuario))

    def has_user(self, usuario: str) -> bool:
        return usuario in self._usuarios

    def has_perm(self, usuario: str, perm: str, path: str | None = None) -> bool:
        return perm == "w"

    def get_perms(self, usuario: str) -> str:
        return "w"

    def get_msg_login(self, usuario: str) -> str:
        return "Conectado."

    def get_msg_quit(self, usuario: str) -> str:
        return "Hasta luego."

    def impersonate_user(self, usuario: str, clave: str) -> None:
        """No se usan cuentas del sistema."""

    def terminate_impersonation(self, usuario: str) -> None:
        """No se usan cuentas del sistema."""
